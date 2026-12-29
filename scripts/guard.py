#!/usr/bin/env python3
"""guard.py - the rules that used to be prose, enforced.

  guard.py install            git pre-commit hook + Claude Code Bash hook, in this project only
  guard.py uninstall          remove both, put a previous pre-commit hook back
  guard.py status             what is installed, and whether a fleet is on
  guard.py owners             show who may commit what (recon/owners.json)
  guard.py owners ROLE GLOB [GLOB...]    set one role's paths; a fleet is on from the first one
  guard.py owners --clear     the fleet is over
  guard.py --selftest

Two seat belts. Neither replaces the rules in SKILL.md; both stop the mistakes
that have already happened.

1. Commit ownership (git pre-commit, only while recon/owners.json exists).
   Every commit names its role: SITECOPY_ROLE=<role> git commit -m ... -- <paths>.
   A path outside that role's globs is refused, so `git add -A` can no longer
   sweep another agent's work into the wrong commit. A role always owns
   recon/handback/<role>.json. The lead owns whatever no other role claims.

2. Commands (Claude Code PreToolUse hook on Bash):
   always      canvas pull                         deletes local components, reverts global.css
               canvas push without --no-pages      unless run in a folder stage_pages.py made
   in a fleet  git add -A / --all / -u / .         the index is shared
               git commit -a / --no-verify
               git reset --hard, git stash, git clean, git checkout . / git restore .
   The one allowed pull (references/page-templates.md, in a separate worktree)
   is written  SITECOPY_ALLOW=pull npx canvas pull ...

Globs: * stays inside one folder, ** crosses folders. Paths are relative to the project.
"""
import json, os, re, shlex, subprocess, sys, tempfile
from pathlib import Path

OWNERS = Path('recon/owners.json')
SETTINGS = Path('.claude/settings.local.json')
MARK = '# site-copy guard'
HOOK_CMD = 'python3 "$CLAUDE_PROJECT_DIR/scripts/guard.py" bash'


# ---------- ownership ----------
def glob_re(glob):
    out, i = '', 0
    while i < len(glob):
        if glob.startswith('**/', i): out += '(?:.*/)?'; i += 3
        elif glob.startswith('**', i): out += '.*'; i += 2
        elif glob[i] == '*': out += '[^/]*'; i += 1
        elif glob[i] == '?': out += '[^/]'; i += 1
        else: out += re.escape(glob[i]); i += 1
    return re.compile(out + r'\Z')


def matches(path, globs):
    return any(glob_re(g).match(path) for g in globs)


def load_owners(project='.'):
    f = Path(project) / OWNERS
    if not f.exists():
        return None
    try:
        return json.loads(f.read_text()).get('roles') or {}
    except ValueError:
        sys.exit(f'{f} is not valid JSON: fix it or run scripts/guard.py owners --clear')


def owner_of(path, roles):
    """The role that claims a path; 'lead' when nobody does."""
    return next((r for r, globs in roles.items() if r != 'lead' and matches(path, globs)), 'lead')


def may_commit(role, path, roles):
    if path == f'recon/handback/{role}.json' or matches(path, roles.get(role, [])):
        return True
    return role == 'lead' and owner_of(path, roles) == 'lead'


def pre_commit(project):
    project = os.path.realpath(project)
    roles = load_owners(project)
    if roles is None:
        return 0                                   # no fleet: nothing to check
    top = subprocess.run(['git', 'rev-parse', '--show-toplevel'], capture_output=True, text=True).stdout.strip()
    staged = subprocess.run(['git', 'diff', '--cached', '--name-only', '-z'], capture_output=True, text=True).stdout.split('\0')
    paths = [os.path.relpath(os.path.join(top, p), project) for p in staged if p]
    paths = [p for p in paths if not p.startswith('..')]
    role = os.environ.get('SITECOPY_ROLE', '')
    if role != 'lead' and role not in roles:
        print(f"site-copy guard: a fleet is on (recon/owners.json), so every commit names its role:\n"
              f"  SITECOPY_ROLE=<role> git commit -m \"...\" -- <paths you own>\n"
              f"  roles: {', '.join(sorted({*roles, 'lead'}))}", file=sys.stderr)
        return 1
    bad = [p for p in paths if not may_commit(role, p, roles)]
    if bad:
        print(f"site-copy guard: role '{role}' may not commit:", file=sys.stderr)
        for p in bad[:20]:
            print(f'  {p}   (owner: {owner_of(p, roles)})', file=sys.stderr)
        print("Commit by pathspec, only what you own: git commit -m \"...\" -- <paths>. Someone else's bug goes into "
              f"recon/handback/{role}.json with a probe, not into their file.", file=sys.stderr)
        return 1
    return 0


# ---------- commands ----------
SEP = re.compile(r'&&|\|\||[;|\n()]')
RUNNERS = {'npx', 'bunx', 'pnpx'}
MANAGERS = {'npm', 'pnpm', 'yarn', 'bun'}


def parse(segment):
    """(env, words) of one simple command, package runners removed."""
    try:
        words = shlex.split(segment)
    except ValueError:
        words = segment.split()
    env = {}
    while words and re.match(r'^[A-Za-z_][A-Za-z0-9_]*=', words[0]):
        k, v = words.pop(0).split('=', 1)
        env[k] = v
    if words and words[0] in RUNNERS | MANAGERS:
        manager = words.pop(0) in MANAGERS
        if manager and words and words[0] in ('exec', 'dlx', 'x'):
            words.pop(0)
        while words and words[0].startswith('-'):
            words.pop(0)
    return env, words


def git_sub(words):
    i = 1
    while i < len(words) and words[i].startswith('-'):
        i += 2 if words[i] in ('-C', '-c', '--git-dir', '--work-tree') else 1
    return (words[i], words[i + 1:]) if i < len(words) else ('', [])


def flags(args, takes_value='mFCct'):
    """Long flags and the letters of short ones, skipping values such as the commit message."""
    long, short, i = set(), set(), 0
    while i < len(args):
        a = args[i]
        if a == '--':
            break
        if a.startswith('--'):
            long.add(a.split('=')[0])
        elif a.startswith('-') and len(a) > 1:
            short |= set(a[1:])
            if a[-1] in takes_value:
                i += 1
        i += 1
    return long, short


def pathspecs(args):
    rest = args[args.index('--') + 1:] if '--' in args else [a for a in args if not a.startswith('-')]
    return rest


def verdict(command, cwd, fleet):
    """Why this command is refused, or None."""
    cwd = Path(cwd)
    for segment in (s.strip() for s in SEP.split(command)):
        if not segment:
            continue
        env, words = parse(segment)
        if not words:
            continue
        head = os.path.basename(words[0])
        if head == 'cd' and len(words) > 1:
            cwd = (cwd / os.path.expanduser(words[1])).resolve()
            continue
        if head == 'canvas':
            sub = next((w for w in words[1:] if not w.startswith('-')), '')
            if sub == 'pull' and env.get('SITECOPY_ALLOW') != 'pull':
                return ('canvas pull deletes local components and reverts global.css and pages. It is never a diagnostic. '
                        'The one allowed use is in a separate worktree (references/page-templates.md), written as '
                        'SITECOPY_ALLOW=pull npx canvas pull ...')
            if sub == 'push' and '--no-pages' not in words and not (cwd / '.stage_pages').exists():
                return ('a canvas push without --no-pages sends pages from this folder (duplicates, empty images) and, with page '
                        'templates on, deletes the site\'s templates. Components: npx canvas push --yes --no-pages '
                        '--no-content-templates --no-page-templates. Pages: only the command scripts/stage_pages.py prints, '
                        'run in the folder it made.')
        if head == 'git' and fleet:
            sub, args = git_sub(words)
            long, short = flags(args)
            if sub == 'add' and (long & {'--all', '--update'} or short & {'A', 'u'} or set(pathspecs(args)) & {'.', ':/', '*'}):
                return ('a fleet shares one git index: this would stage other agents\' work. Do not stage at all; commit by '
                        'pathspec: SITECOPY_ROLE=<role> git commit -m "..." -- <paths you own>')
            if sub == 'commit' and (long & {'--all', '--no-verify'} or short & {'a', 'n'}):
                return ('in a fleet, commit by pathspec and through the ownership check: '
                        'SITECOPY_ROLE=<role> git commit -m "..." -- <paths you own> (no -a, no --no-verify)')
            if (sub == 'reset' and '--hard' in long) or sub in ('stash', 'clean') and (args[:1] not in (['list'], ['show'])):
                return f'git {sub} rewrites the whole shared tree and destroys other agents\' uncommitted work. Report the problem to the lead.'
            if sub in ('checkout', 'restore') and set(pathspecs(args)) & {'.', ':/', '*'}:
                return f'git {sub} . throws away every agent\'s uncommitted work. Name only files you own.'
    return None


def bash_hook():
    try:
        event = json.load(sys.stdin)
        if event.get('tool_name') != 'Bash':
            return 0
        command = (event.get('tool_input') or {}).get('command') or ''
        project = os.environ.get('CLAUDE_PROJECT_DIR') or event.get('cwd') or '.'
        why = verdict(command, event.get('cwd') or project, load_owners(project) is not None)
    except SystemExit:
        raise
    except Exception:                               # a broken guard must not block every command
        return 0
    if why:
        print(f'site-copy guard: {why}', file=sys.stderr)
        return 2                                    # Claude Code: block the call, show this to the model
    return 0


# ---------- install ----------
def git(*args):
    return subprocess.run(['git', *args], capture_output=True, text=True).stdout.strip()


def hook_file():
    """(path, None), or (None, why) when the hook has to be added by hand."""
    if not git('rev-parse', '--git-dir'):
        return None, 'not a git repository'
    if git('config', '--get', 'core.hooksPath'):
        return None, ('core.hooksPath is set (husky or similar). Add this line to that pre-commit hook yourself: '
                      'python3 scripts/guard.py pre-commit --project "$PWD" || exit 1')
    return Path(git('rev-parse', '--git-path', 'hooks')) / 'pre-commit', None


def settings():
    try:
        return json.loads(SETTINGS.read_text()) if SETTINGS.exists() else {}
    except ValueError:
        return None


def ours(entry):
    return any('scripts/guard.py' in (h.get('command') or '') for h in entry.get('hooks') or [])


def install():
    f, why = hook_file()
    if f is None:
        print(f'git hook NOT installed: {why}')
    else:
        prev = f.with_name(f.name + '.sitecopy-prev')
        if f.exists() and MARK not in f.read_text(errors='replace'):
            if prev.exists():
                sys.exit(f'{f} and {prev} both exist: move one away first')
            f.rename(prev)
        f.parent.mkdir(parents=True, exist_ok=True)
        project = shlex.quote(os.path.realpath('.'))
        f.write_text(f'#!/bin/sh\n{MARK} (scripts/guard.py uninstall removes it)\nP={project}\n'
                     '[ -f "$P/scripts/guard.py" ] || exit 0\n'
                     'python3 "$P/scripts/guard.py" pre-commit --project "$P" || exit 1\n'
                     '[ -x "$0.sitecopy-prev" ] && exec "$0.sitecopy-prev" "$@"\nexit 0\n')
        f.chmod(0o755)
        print(f'git hook installed: {f}' + (f' (the previous hook still runs, kept as {prev.name})' if prev.exists() else ''))
    s = settings()
    if s is None:
        print(f'Claude Code hook NOT installed: {SETTINGS} is not valid JSON')
    else:
        pre = s.setdefault('hooks', {}).setdefault('PreToolUse', [])
        entry = {'matcher': 'Bash', 'hooks': [{'type': 'command', 'command': HOOK_CMD}]}
        try:
            if not any(ours(e) for e in pre):
                pre.append(entry)
                SETTINGS.parent.mkdir(parents=True, exist_ok=True)
                SETTINGS.write_text(json.dumps(s, indent=2) + '\n')
            print(f'Claude Code hook installed: {SETTINGS} (takes effect in sessions started after this)')
        except OSError as ex:                        # some setups do not let a script write there
            print(f'Claude Code hook NOT installed ({ex}). Ask the user to add this under hooks.PreToolUse in {SETTINGS}:\n  {json.dumps(entry)}')
    return 0


def uninstall():
    f, _ = hook_file()
    if f is not None and f.exists() and MARK in f.read_text(errors='replace'):
        f.unlink()
        prev = f.with_name(f.name + '.sitecopy-prev')
        if prev.exists():
            prev.rename(f)
        print(f'git hook removed: {f}')
    s = settings()
    if s and any(ours(e) for e in (s.get('hooks') or {}).get('PreToolUse') or []):
        s['hooks']['PreToolUse'] = [e for e in s['hooks']['PreToolUse'] if not ours(e)]
        if not s['hooks']['PreToolUse']: del s['hooks']['PreToolUse']
        if not s['hooks']: del s['hooks']
        SETTINGS.write_text(json.dumps(s, indent=2) + '\n')
        print(f'Claude Code hook removed: {SETTINGS}')
    return 0


def status():
    f, why = hook_file()
    git_ok = f is not None and f.exists() and MARK in f.read_text(errors='replace')
    s = settings()
    claude_ok = bool(s) and any(ours(e) for e in (s.get('hooks') or {}).get('PreToolUse') or [])
    print(f"git pre-commit hook: {'installed' if git_ok else 'missing' + (f' ({why})' if why else '')}")
    print(f"Claude Code Bash hook: {'installed' if claude_ok else 'missing'}")
    roles = load_owners()
    print('fleet: ' + ('off (no recon/owners.json)' if roles is None else f"on, roles: {', '.join(sorted({*roles, 'lead'}))}"))
    return 0 if git_ok and claude_ok else 1


def owners(args):
    if args == ['--clear']:
        if OWNERS.exists():
            OWNERS.unlink()
        print('fleet off: recon/owners.json removed')
        return 0
    roles = load_owners() or {}
    if args:
        role, globs = args[0], args[1:]
        if not globs or not re.match(r'^[A-Za-z0-9_-]+$', role):
            sys.exit(__doc__)
        for other, theirs in roles.items():
            both = sorted(set(globs) & set(theirs)) if other != role else []
            if both:
                sys.exit(f"{', '.join(both)} already belongs to '{other}': one path, one owner")
        roles[role] = globs
        OWNERS.parent.mkdir(parents=True, exist_ok=True)
        OWNERS.write_text(json.dumps({'roles': roles}, indent=1) + '\n')
    if not roles:
        print('no roles yet: scripts/guard.py owners ROLE GLOB [GLOB...]')
    for role, globs in sorted(roles.items()):
        print(f"{role:<16}{'  '.join(globs)}")
    return 0


# ---------- selftest ----------
def selftest():
    r = {'header': ['src/components/navigation/**', 'page-templates/**'], 'hero': ['src/components/hero*/**', 'pages/home.json', 'scripts/build_home.py']}
    ok = lambda role, path: may_commit(role, path, r)
    assert ok('header', 'src/components/navigation/index.jsx') and ok('header', 'page-templates/default.json')
    assert not ok('header', 'src/components/hero/index.jsx') and not ok('hero', 'src/global.css')
    assert ok('hero', 'src/components/heroBanner/component.yml') and ok('hero', 'recon/handback/hero.json')
    assert not ok('hero', 'recon/handback/header.json') and not ok('hero', 'pages/about.json')
    assert ok('lead', 'src/global.css') and ok('lead', 'recon/parity.json') and not ok('lead', 'pages/home.json')
    assert not matches('src/components/a/b.jsx', ['src/components/*']) and matches('a/b/c.md', ['a/**/c.md']) and matches('a/c.md', ['a/**/c.md'])

    with tempfile.TemporaryDirectory() as t:
        stage = Path(t) / 'stage'; stage.mkdir(); (stage / '.stage_pages').write_text('')
        v = lambda cmd, fleet=False: verdict(cmd, t, fleet)
        for cmd in ('npx canvas pull', 'cd x && npx canvas pull --yes', 'npx --yes canvas push', 'npx canvas push --yes',
                    'npm run code:fix && npx canvas push --no-content-templates --no-page-templates', './node_modules/.bin/canvas pull'):
            assert v(cmd), cmd
        for cmd in ('npx canvas push --yes --no-pages --no-content-templates --no-page-templates', 'npx canvas validate',
                    'SITECOPY_ALLOW=pull npx canvas pull --yes --no-pages', 'rg "canvas pull" SKILL.md', 'echo canvas push',
                    f'(cd {stage} && npx canvas push --no-content-templates --no-page-templates --no-include-brand-kit)',
                    'git add -A', 'git commit -am x', 'git stash'):
            assert not v(cmd), cmd
        for cmd in ('git add -A', 'git add .', 'git add --all', 'git -C . add -u', 'git commit -am "wip"', 'git commit -a -m wip',
                    'git commit --no-verify -m x -- a', 'git commit -n -m x', 'git reset --hard', 'git reset --hard HEAD~1',
                    'git stash', 'git stash pop', 'git clean -fd', 'git checkout .', 'git checkout -- .', 'git restore .'):
            assert v(cmd, True), cmd
        for cmd in ('git add src/components/hero/index.jsx', 'git commit -m "wip: add -A to docs" -- pages/home.json', 'git status',
                    'SITECOPY_ROLE=hero git commit -m wip -- pages/home.json', 'git diff', 'git stash list', 'git checkout -- pages/home.json',
                    'git log -n 3', 'git reset pages/home.json'):
            assert not v(cmd, True), cmd

        repo = Path(t) / 'repo'; (repo / 'scripts').mkdir(parents=True)
        me = Path(__file__).resolve()
        (repo / 'scripts/guard.py').write_bytes(me.read_bytes())
        env = {**os.environ, 'GIT_AUTHOR_NAME': 't', 'GIT_AUTHOR_EMAIL': 't@t', 'GIT_COMMITTER_NAME': 't', 'GIT_COMMITTER_EMAIL': 't@t',
               'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_SYSTEM': os.devnull}
        env.pop('SITECOPY_ROLE', None)
        def run(*cmd, role=None, **kw):
            e = {**env, **({'SITECOPY_ROLE': role} if role else {})}
            return subprocess.run(list(cmd), cwd=repo, env=e, capture_output=True, text=True, **kw)
        run('git', 'init', '-q')
        hooks = repo / '.git/hooks'; hooks.mkdir(exist_ok=True)
        (hooks / 'pre-commit').write_text('#!/bin/sh\necho previous-hook-ran\n'); (hooks / 'pre-commit').chmod(0o755)
        assert run(sys.executable, 'scripts/guard.py', 'install').returncode == 0
        assert run(sys.executable, 'scripts/guard.py', 'install').returncode == 0          # twice is harmless
        assert run(sys.executable, 'scripts/guard.py', 'status').returncode == 0
        for p in ('src/components/navigation/index.jsx', 'src/components/hero/index.jsx', 'src/global.css', 'pages/home.json'):
            (repo / p).parent.mkdir(parents=True, exist_ok=True); (repo / p).write_text('1')
        run('git', 'add', 'scripts')
        c = run('git', 'commit', '-m', 'no fleet')
        assert c.returncode == 0 and 'previous-hook-ran' in c.stdout + c.stderr, c.stderr   # no fleet: free, old hook kept
        run(sys.executable, 'scripts/guard.py', 'owners', 'header', 'src/components/navigation/**')
        run(sys.executable, 'scripts/guard.py', 'owners', 'hero', 'src/components/hero/**', 'pages/home.json')
        assert run(sys.executable, 'scripts/guard.py', 'owners', 'x', 'pages/home.json').returncode != 0   # one path, one owner
        run('git', 'add', 'src/components/hero/index.jsx')
        assert run('git', 'commit', '-m', 'x').returncode != 0                            # no role
        assert run('git', 'commit', '-m', 'x', role='header').returncode != 0             # not the header's file
        assert run('git', 'commit', '-m', 'x', role='hero').returncode == 0
        run('git', 'add', '-A')                                                           # the sweep
        assert run('git', 'commit', '-m', 'x', role='hero').returncode != 0
        assert run('git', 'commit', '-m', 'x', '--', 'pages/home.json', role='hero').returncode == 0   # pathspec still works
        (repo / 'pages/home.json').write_text('2')
        assert run('git', 'commit', '-m', 'x', '--', 'pages/home.json', 'src/global.css', role='lead').returncode != 0   # the hero's page
        assert run('git', 'commit', '-m', 'x', '--', 'src/global.css', 'recon/owners.json', role='lead').returncode == 0
        run(sys.executable, 'scripts/guard.py', 'owners', '--clear')
        assert run('git', 'commit', '-m', 'x', '--', 'src/components/navigation/index.jsx').returncode == 0   # fleet over
        blocked = run(sys.executable, 'scripts/guard.py', 'bash', input=json.dumps({'tool_name': 'Bash', 'tool_input': {'command': 'npx canvas pull'}, 'cwd': str(repo)}))
        assert blocked.returncode == 2 and 'canvas pull' in blocked.stderr
        assert run(sys.executable, 'scripts/guard.py', 'bash', input='not json').returncode == 0
        assert run(sys.executable, 'scripts/guard.py', 'uninstall').returncode == 0
        assert 'previous-hook-ran' in (hooks / 'pre-commit').read_text() and not json.loads((repo / SETTINGS).read_text())
    print('guard selftest ok')
    return 0


def main():
    cmd, *a = sys.argv[1:] or ['']
    if cmd == 'pre-commit':
        return pre_commit(a[1] if a[:1] == ['--project'] and len(a) > 1 else '.')
    if cmd == 'bash': return bash_hook()
    if cmd == 'install': return install()
    if cmd == 'uninstall': return uninstall()
    if cmd == 'status': return status()
    if cmd == 'owners': return owners(a)
    if cmd == '--selftest': return selftest()
    sys.exit(__doc__)


if __name__ == '__main__':
    sys.exit(main())
