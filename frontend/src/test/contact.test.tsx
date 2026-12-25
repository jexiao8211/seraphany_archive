import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { Link } from 'react-router-dom'
import Footer from '../components/Footer'
import ContactPage from '../pages/ContactPage'
import RentalsPage from '../pages/RentalsPage'
import UnsubscribePage from '../pages/UnsubscribePage'
import * as api from '../services/api'
import { customer, refusal, renderApp } from './helpers'

vi.mock('../services/api')

const DATE = 'Preferred date (optional)'

describe('contact form', () => {
  beforeEach(() => {
    vi.mocked(api.getCurrentUser).mockRejectedValue(new Error('guest'))
  })

  it('knows who is logged in, and says thank you once it is sent', async () => {
    vi.mocked(api.getCurrentUser).mockResolvedValue(customer)
    renderApp(<ContactPage />)
    await waitFor(() => expect(screen.getByLabelText('Name')).toHaveValue('Jane Doe'))
    await userEvent.type(screen.getByLabelText('Message'), 'Hello')
    await userEvent.click(screen.getByRole('button', { name: 'Send' }))

    expect(await screen.findByText("Thank you. We'll reply to jane@example.com.")).toHaveFocus()
    expect(screen.queryByLabelText('Message')).not.toBeInTheDocument()
    expect(api.sendMessage).toHaveBeenCalledWith({
      topic: 'general',
      name: 'Jane Doe',
      email: 'jane@example.com',
      message: 'Hello',
    })
  })

  it('keeps the message when sending fails', async () => {
    vi.mocked(api.sendMessage).mockRejectedValueOnce(new Error('offline'))
    vi.mocked(api.getCurrentUser).mockResolvedValue(customer)
    renderApp(<ContactPage />)
    await waitFor(() => expect(screen.getByLabelText('Name')).toHaveValue('Jane Doe'))
    await userEvent.type(screen.getByLabelText('Message'), 'Hello')
    await userEvent.click(screen.getByRole('button', { name: 'Send' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Could not send your message')
    expect(screen.getByLabelText('Message')).toHaveValue('Hello')
  })

  it('asks for a date only when it is about a rental or a visit', async () => {
    renderApp(<ContactPage />)
    expect(screen.queryByLabelText(DATE)).not.toBeInTheDocument()
    await userEvent.selectOptions(screen.getByLabelText('About'), 'appointment')
    expect(screen.getByLabelText(DATE)).toBeInTheDocument()
  })

  it('refuses a date in the past', async () => {
    renderApp(<RentalsPage />)
    await userEvent.type(screen.getByLabelText('Name'), 'Jane')
    await userEvent.type(screen.getByLabelText('Email'), 'jane@example.com')
    await userEvent.type(screen.getByLabelText('Message'), 'The silk dress')
    await userEvent.type(screen.getByLabelText(DATE), '2020-01-01')
    await userEvent.click(screen.getByRole('button', { name: 'Send' }))
    expect(api.sendMessage).not.toHaveBeenCalled()

    await userEvent.clear(screen.getByLabelText(DATE))
    await userEvent.type(screen.getByLabelText(DATE), '2099-01-01')
    await userEvent.click(screen.getByRole('button', { name: 'Send' }))
    expect(api.sendMessage).toHaveBeenCalledWith(
      expect.objectContaining({ topic: 'rental', preferred_date: '2099-01-01' })
    )
  })
})

describe('newsletter', () => {
  beforeEach(() => {
    vi.mocked(api.getCurrentUser).mockRejectedValue(new Error('guest'))
  })

  it('subscribes, and says when that did not work', async () => {
    vi.mocked(api.subscribe).mockRejectedValueOnce(new Error('offline'))
    renderApp(<Footer />)
    await userEvent.type(screen.getByLabelText(/newsletter/i), 'jane@example.com')
    await userEvent.click(screen.getByRole('button', { name: 'Subscribe' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Could not sign you up')

    await userEvent.click(screen.getByRole('button', { name: 'Subscribe' }))
    expect(await screen.findByText(/you're on the list/i)).toBeInTheDocument()
    expect(api.subscribe).toHaveBeenLastCalledWith('jane@example.com')
  })

  it('unsubscribes only after asking', async () => {
    renderApp(<UnsubscribePage />, { path: '/unsubscribe#secret' })
    expect(api.unsubscribe).not.toHaveBeenCalled()
    await userEvent.click(screen.getByRole('button', { name: 'Unsubscribe' }))
    expect(await screen.findByText(/^Done/)).toBeInTheDocument()
    expect(api.unsubscribe).toHaveBeenCalledWith('secret')
  })

  it('asks again for a second link that is opened in the same tab', async () => {
    const invalid = 'This link is not complete or not valid'
    vi.mocked(api.unsubscribe).mockRejectedValueOnce(refusal(invalid, 404))
    renderApp(
      <>
        <Link to="/unsubscribe#second">Second link</Link>
        <Link to="/unsubscribe#third">Third link</Link>
        <UnsubscribePage />
      </>,
      { path: '/unsubscribe#first' }
    )
    await userEvent.click(screen.getByRole('button', { name: 'Unsubscribe' }))
    expect(await screen.findByRole('alert')).toHaveTextContent(invalid)

    await userEvent.click(screen.getByText('Second link'))
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Unsubscribe' }))
    expect(await screen.findByText(/^Done/)).toBeInTheDocument()

    await userEvent.click(screen.getByText('Third link'))
    await userEvent.click(await screen.findByRole('button', { name: 'Unsubscribe' }))
    expect(api.unsubscribe).toHaveBeenLastCalledWith('third')
  })
})
