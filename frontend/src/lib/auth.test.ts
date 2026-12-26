import assert from 'node:assert/strict'
import { test } from 'node:test'
import { getUser, logIn } from './auth.ts'

const answer = (status: number, body: unknown) => {
  globalThis.fetch = async () => Response.json(body, { status })
}

test('tells "not logged in" from "not available"', async () => {
  answer(200, { name: 'Asha' })
  assert.deepEqual(await getUser(), { name: 'Asha' })
  answer(401, { detail: 'Log in first.' })
  assert.equal(await getUser(), null)
  answer(503, {})
  await assert.rejects(getUser(), /not available/)
})

test('shows why a login failed', async () => {
  answer(401, { detail: 'The username, email, or password is wrong.' })
  await assert.rejects(logIn('login', {}), /password is wrong/)
  answer(422, { detail: [{ msg: 'too short' }] })
  await assert.rejects(logIn('register', {}), /Check what/)
  globalThis.fetch = async () => Promise.reject(new TypeError())
  await assert.rejects(logIn('login', {}), /not available/)
})
