import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { Login } from './Login'

function renderLogin() {
  return render(<MemoryRouter><Login /></MemoryRouter>)
}

describe('Login page', () => {
  it('asks for email, not username', () => {
    renderLogin()
    expect(screen.getByLabelText('Email', { selector: 'input' })).toHaveAttribute('type', 'email')
    expect(screen.queryByText('Username')).not.toBeInTheDocument()
  })

  it('validates before calling the server', async () => {
    renderLogin()
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }))
    expect(await screen.findByText('Enter the email address on your account')).toBeInTheDocument()
    expect(screen.getByText('Enter your password')).toBeInTheDocument()
  })

  it('has forgot password but no public sign-up', () => {
    renderLogin()
    expect(screen.queryByRole('link', { name: 'Create an account' })).not.toBeInTheDocument()
    expect(screen.getByText('No account? Ask your administrator.')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Forgot password?' })).toHaveAttribute('href', '/forgot-password')
  })

  it('switches to sign-in by email code', async () => {
    renderLogin()
    await userEvent.click(screen.getByRole('button', { name: 'Email code' }))
    expect(screen.getByRole('button', { name: 'Send code' })).toBeInTheDocument()
  })
})
