export const meta = {
  name: 'site-copy-fleet',
  description:
    'The fleet part of the site-copy skill (Steps 5 to 7, desktop pass): check the hand-over, run one agent per role from recon/BRIEF.md, then measure. It holds no pipeline rules of its own: agents work from references/agent-brief.md and the scripts decide every gate.',
  whenToUse:
    'Only after the lead has finished Steps 0.5 to 4 by hand (questions answered by the user, capture, derive, tokens, media, menus), started Workbench, written recon/BRIEF.md, set the owners with scripts/guard.py and installed the guards. Never for pre-flight, capture, push or anything that needs the user.',
  phases: [{ title: 'Check' }, { title: 'Build' }, { title: 'Measure' }],
}

// args: {
//   project: string            absolute path of the Nebula project
//   site:    string            the live site being copied (for the prompt only; no agent loads it)
//   roles:   [{ role: string, section: string }]
//                              role    = a role in recon/owners.json
//                              section = that role's part of the brief: what it owns, in build
//                                        order, its gate page, the nav states to capture
// }
const { project, site, roles } = args || {}
if (!project || !site || !Array.isArray(roles) || roles.length === 0) {
  throw new Error('site-copy-fleet needs args: { project, site, roles: [{ role, section }] }')
}

const CHECK = {
  type: 'object',
  required: ['ok'],
  properties: {
    ok: { type: 'boolean' },
    blockers: { type: 'array', items: { type: 'string' } },
  },
}

// The same shape as recon/handback/<role>.json (scripts/handback.py).
const HANDBACK = {
  type: 'object',
  required: ['role', 'done'],
  properties: {
    role: { type: 'string' },
    done: { type: 'boolean' },
    handbackFile: { type: 'string' },
    blockedOn: { type: 'string' },
    decisionsForLead: { type: 'array', items: { type: 'string' } },
  },
}

const MEASURE = {
  type: 'object',
  required: ['viewsLeft'],
  properties: {
    viewsLeft: { type: 'number' },
    componentsUngated: { type: 'number' },
    diffPassOutput: { type: 'string' },
    gateStatus: { type: 'string' },
    findings: { type: 'string' },
  },
}

// ---------- Check: is the hand-over complete? Read only. ----------
phase('Check')
const check = await agent(
  `Working directory: ${project}. Read-only check before a site-copy fleet starts. Change nothing.
   Report a blocker for each of these that does not hold:
   1. recon/BRIEF.md, recon/viewports.json, recon/bands.json, recon/catalog.json and src/global.css exist.
   2. \`jq '._ceiling.parity' recon/parity.json\` prints a number (the capture ceiling is recorded).
   3. \`python3 scripts/guard.py status\` exits 0 and says the fleet is on.
   4. \`python3 scripts/guard.py owners\` lists every one of these roles: ${roles.map((r) => r.role).join(', ')}.
   5. recon/project.json has a previewUrl, and that URL answers for one page slug from recon/pages.json.
   6. \`git status --short\` shows no changes outside recon/.
   Return {ok, blockers[]}.`,
  { phase: 'Check', schema: CHECK },
)
if (!check || !check.ok) {
  log(`Fleet not started: ${(check && check.blockers ? check.blockers : ['check returned nothing']).join('; ')}`)
  return { started: false, blockers: check ? check.blockers : ['check returned nothing'] }
}

// ---------- Build: one agent per role, one tree, one Workbench. ----------
// No worktrees on purpose: Workbench serves this one tree, and the commit hook
// (scripts/guard.py) keeps each role inside its own files.
phase('Build')
const handbacks = (
  await parallel(
    roles.map((r) => () =>
      agent(
        `You are the ${r.role} agent in a site-copy fleet rebuilding ${site} as Drupal Canvas code components.
         Working directory: ${project}.
         Read these two files in full before anything else, and work by them:
           1. the site-copy skill's references/agent-brief.md (how a fleet agent works, what it never does)
           2. recon/BRIEF.md (this run: port, measured facts, who owns what)
         Do not read the skill's SKILL.md: the steps in it that are not in the brief belong to the lead.
         Your role in recon/owners.json is "${r.role}". Commit as: SITECOPY_ROLE=${r.role} git commit -m "..." -- <paths you own>
         Your part of the work:
         ${r.section}
         When you are done or blocked, write recon/handback/${r.role}.json, run
         \`python3 scripts/handback.py check ${r.role}\`, commit it, and return
         {role, done, handbackFile, blockedOn, decisionsForLead[]}.`,
        { label: `build:${r.role}`, phase: 'Build', schema: HANDBACK },
      ),
    ),
  )
).filter(Boolean)

// ---------- Measure: the scripts' own numbers, not the agents' reports. ----------
phase('Measure')
const measure = await agent(
  `Working directory: ${project}. Run these three commands, change nothing, fix nothing, and return their output.
   1. \`scripts/diff_pass.sh desktop\`             -> diffPassOutput, and viewsLeft from its last line ("N view(s) left to fix")
   2. \`python3 scripts/component_gate.py status\` -> gateStatus, and componentsUngated (0 when it exits 0)
   3. \`python3 scripts/handback.py merge\`        -> findings
   Return {viewsLeft, componentsUngated, diffPassOutput, gateStatus, findings}.`,
  { phase: 'Measure', schema: MEASURE },
)

// The lead takes it from here: apply the merged findings, tell nobody a score
// that predates a global fix, run the tablet and mobile pass, the review round
// and Step 8. None of that is automated here, because each needs the lead's
// judgment or the user's answer.
return { started: true, handbacks, measure }
