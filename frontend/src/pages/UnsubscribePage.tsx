import AuthCard from '../components/AuthCard'
import { FormError, FormSuccess } from '../components/FormMessage'
import { useLinkToken } from '../hooks/useLinkToken'
import { useSingleMutation } from '../hooks/useSingleMutation'
import { unsubscribe } from '../services/api'

/** Asks first, because some mail programs open every link in a mail by themselves. */
export default function UnsubscribePage() {
  const token = useLinkToken()
  const leave = useSingleMutation({ mutationFn: () => unsubscribe(token) })

  const renderContent = () => {
    if (!token) return <p>This link is not complete. Open it from the newsletter again.</p>
    if (leave.isSuccess) {
      return <FormSuccess>Done. You won't get any more newsletters.</FormSuccess>
    }
    return (
      <>
        <FormError error={leave.error} fallback="Could not unsubscribe you. Please try again." />
        <button
          onClick={() => leave.mutate()}
          disabled={leave.isPending}
          className="button primary block"
        >
          Unsubscribe
        </button>
      </>
    )
  }

  return <AuthCard title="Stop getting our newsletter?">{renderContent()}</AuthCard>
}
