import { readFileSync } from 'node:fs'
import { expect, it } from 'vitest'
import { CHECKS, SEQUENCES_COMMAND } from './checks.ts'

// The README list is the specification for the script; these tests catch a check that one has and the other has not.
const readme = readFileSync(new URL('../../README.md', import.meta.url), 'utf8')
const checklist = readme.slice(readme.indexOf('### Checks'))

it('D11 the script has the README user-interface checks, with the same numbers and titles', () => {
  const readmeChecks = [...checklist.matchAll(/^\s*(\d+)\. \[ \] \*\*(.+?)\.\*\*/gm)]
    .map(([, number, title]) => ({ number: Number(number), title }))
  expect(readmeChecks.length).toBeGreaterThan(0)
  expect(CHECKS.map(({ number, title }) => ({ number, title }))).toEqual(readmeChecks)
})

it('D11 the README states the number of checks and the command for the sequences that the script uses', () => {
  expect(readme).toContain(`The ${CHECKS.length} checks below`)
  expect(readme).toContain(`runs the ${CHECKS.length} checks`)
  expect(readme).toContain(SEQUENCES_COMMAND)
})
