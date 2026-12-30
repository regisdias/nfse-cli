---
tipo: decisao
data: 2026-12-30
---
# Living documentation and vault language

**Decision by Regis (tech lead), 30/12/2026.** Applies to everyone who works on this project, people and agents.
The working rule is in `CLAUDE.md` ("Documentation and vault").

## 1. Outdated documentation is worse than none

- When a subject changes (screen, rule, feature, flow), the old note is rewritten or deleted in the same delivery,
  never kept next to the new one, so the AI does not find the old version and take it as truth.
- Every behaviour change updates the knowledge notes of that subject. Whoever delivers searches the vault for the
  subject and fixes any note that contradicts the new behaviour.
- An archived card (`pendentes/arquivo/`) is only the history of what was done; it is never a source of the current
  state.

## 2. The vault separates knowledge from tasks

- **Knowledge** (business rules, glossary, technical notes, guides, decisions, orientations) is written in
  English: it is the AI's memory between sessions and serves any language; the AI answers each person in their own
  language.
- **Tasks and cards** (`pendentes/`) stay in the team's language, because people read them directly.
- **Transition:** a new knowledge note is born in English; an existing one moves to English when it is edited. No
  mass translation now and no file renames, so `[[...]]` links do not break.

Related: [[Fluxo de branches]], [[Estrutura de teste]].
