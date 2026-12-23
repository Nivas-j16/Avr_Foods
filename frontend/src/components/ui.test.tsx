import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { Field, Pagination } from './ui'

describe('Pagination', () => {
  it('renders nothing when there are no records', () => {
    const { container } = render(<Pagination page={1} count={0} onChange={() => {}} />)
    expect(container).toBeEmptyDOMElement()
  })

  it('disables Previous on the first page and moves forward', async () => {
    const onChange = vi.fn()
    render(<Pagination page={1} count={45} pageSize={20} onChange={onChange} />)
    expect(screen.getByText('Page 1 of 3 · 45 records')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Previous' })).toBeDisabled()
    await userEvent.click(screen.getByRole('button', { name: 'Next' }))
    expect(onChange).toHaveBeenCalledWith(2)
  })

  it('disables Next on the last page', () => {
    render(<Pagination page={3} count={45} pageSize={20} onChange={() => {}} />)
    expect(screen.getByRole('button', { name: 'Next' })).toBeDisabled()
  })
})

describe('Field', () => {
  it('shows the error instead of the hint', () => {
    render(<Field label="GSTIN" hint="Optional" error="Enter a valid GSTIN"><input /></Field>)
    expect(screen.getByText('Enter a valid GSTIN')).toBeInTheDocument()
    expect(screen.queryByText('Optional')).not.toBeInTheDocument()
  })
})
