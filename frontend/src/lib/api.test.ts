import { AxiosError, AxiosHeaders } from 'axios'
import { describe, expect, it } from 'vitest'
import { apiErrorMessage } from './api'

function axiosError(status: number, data: unknown) {
  const config = { headers: new AxiosHeaders() }
  return new AxiosError('Request failed', 'ERR_BAD_REQUEST', config, null, {
    status, statusText: '', data, headers: {}, config,
  })
}

describe('apiErrorMessage', () => {
  it('shows the server detail message', () => {
    expect(apiErrorMessage(axiosError(400, { detail: 'Only draft orders can be edited.' }))).toBe('Only draft orders can be edited.')
  })

  it('shows the first field error with its field name', () => {
    expect(apiErrorMessage(axiosError(400, { gstin: ['Enter a valid 15-character GSTIN.'] }))).toBe('gstin: Enter a valid 15-character GSTIN.')
  })

  it('hides the field name for general errors', () => {
    expect(apiErrorMessage(axiosError(400, { non_field_errors: ['Not allowed.'] }))).toBe('Not allowed.')
  })

  it('falls back for non-HTTP errors', () => {
    expect(apiErrorMessage(new Error('boom'), 'Try again')).toBe('Try again')
  })
})
