import { keepPreviousData, useQuery } from '@tanstack/react-query'
import AdminList from '../../components/admin/AdminList'
import AdminPage from '../../components/admin/AdminPage'
import FilterTabs from '../../components/admin/FilterTabs'
import { useAdminMutation } from '../../components/admin/useAdminMutation'
import { useListParams } from '../../components/admin/useListParams'
import { useToast } from '../../contexts/ToastContext'
import { getMessages, NEWSLETTER_CSV_URL, setMessageDone } from '../../services/api'
import { queryKeys } from '../../services/queryKeys'
import type { ContactMessage, MessageTopic } from '../../types'
import { getErrorMessage } from '../../utils/errors'
import { formatDate } from '../../utils/format'

const TABS = [
  { value: 'new', label: 'New' },
  { value: 'done', label: 'Done' },
]

const TOPICS: Record<MessageTopic, { label: string; subject: string }> = {
  general: { label: 'Question', subject: 'Your message to Seraphany Archive' },
  rental: { label: 'Rental', subject: 'Your rental request to Seraphany Archive' },
  appointment: { label: 'Appointment', subject: 'Your visit to Seraphany Archive' },
}

// A date without a time is midnight in London, which is still the day before in America.
const formatDay = (day: string) =>
  new Date(day).toLocaleDateString([], { timeZone: 'UTC', dateStyle: 'full' })

const replyAddress = ({ email, topic }: ContactMessage) =>
  `mailto:${encodeURIComponent(email).replace('%40', '@')}?subject=${encodeURIComponent(TOPICS[topic].subject)}`

export default function MessagesPage() {
  const { showSuccess, showError } = useToast()
  const { get, page, setPage } = useListParams()
  const done = get('show') === 'done'

  const filters = { done, page }
  const messages = useQuery({
    queryKey: queryKeys.admin.messages(filters),
    queryFn: () => getMessages(filters),
    placeholderData: keepPreviousData,
    staleTime: 0,
  })

  const toggle = useAdminMutation({
    mutationFn: ({ id, is_done }: ContactMessage) => setMessageDone(id, !is_done),
    onSuccess: ({ is_done }) => showSuccess(is_done ? 'Moved to Done' : 'Moved back to New'),
    onError: (error) => showError(getErrorMessage(error, 'Could not change the message.')),
  })

  return (
    <AdminPage
      title="Messages"
      actions={
        <a href={NEWSLETTER_CSV_URL} download className="button secondary small">
          Download newsletter list
        </a>
      }
    >
      <FilterTabs label="Which messages" name="show" tabs={TABS} />
      <AdminList
        query={messages}
        items="messages"
        emptyMessage={done ? 'Nothing here yet' : 'No new messages'}
        onPageChange={setPage}
      >
        {(items) => (
          <ul className="admin-messages">
            {items.map((message) => (
              <li key={message.id} className="card">
                <div className="admin-message-header">
                  <h2>{message.name}</h2>
                  <span className="badge">{TOPICS[message.topic].label}</span>
                  <span className="admin-muted">{formatDate(message.created_at)}</span>
                </div>
                <p className="admin-muted">{message.email}</p>
                {message.preferred_date && (
                  <p>
                    <strong>Preferred date: {formatDay(message.preferred_date)}</strong>
                  </p>
                )}
                <p className="admin-message-text">{message.message}</p>
                <div className="admin-row-actions">
                  <a
                    href={replyAddress(message)}
                    className="button primary small"
                    aria-label={`Reply to ${message.name}`}
                  >
                    Reply
                  </a>
                  <button
                    onClick={() => toggle.mutate(message)}
                    disabled={toggle.isPending}
                    className="button secondary small"
                  >
                    {message.is_done ? 'Move back to New' : 'Mark as done'}
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </AdminList>
    </AdminPage>
  )
}
