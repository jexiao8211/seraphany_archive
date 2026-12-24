import { act, fireEvent, screen } from '@testing-library/react'
import { expect, it, vi } from 'vitest'
import { useSingleMutation } from '../hooks/useSingleMutation'
import { renderApp } from './helpers'

vi.mock('../services/api', () => ({
  getCurrentUser: () => Promise.resolve(null),
  onSessionExpired: () => () => {},
}))

it('ignores a second start while the first runs, and can start again after a failure', async () => {
  let fail: (error: Error) => void = () => {}
  const send = vi.fn(() => new Promise<void>((_, reject) => (fail = reject)))
  function Sender() {
    const { mutate, error } = useSingleMutation({ mutationFn: send })
    return <button onClick={() => mutate()}>{error ? 'Send again' : 'Send'}</button>
  }
  renderApp(<Sender />)
  const button = screen.getByRole('button')
  // Both clicks come before React can redraw, as with a fast double click.
  await act(async () => {
    fireEvent.click(button)
    fireEvent.click(button)
  })
  expect(send).toHaveBeenCalledTimes(1)

  await act(async () => fail(new Error('offline')))
  fireEvent.click(await screen.findByText('Send again'))
  await act(async () => {})
  expect(send).toHaveBeenCalledTimes(2)
})
