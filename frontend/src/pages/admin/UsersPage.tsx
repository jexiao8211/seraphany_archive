import { keepPreviousData, useQuery } from '@tanstack/react-query'
import AdminList from '../../components/admin/AdminList'
import AdminPage from '../../components/admin/AdminPage'
import SearchField from '../../components/admin/SearchField'
import { useAdminMutation } from '../../components/admin/useAdminMutation'
import { useListParams } from '../../components/admin/useListParams'
import { useAuth } from '../../contexts/AuthContext'
import { useToast } from '../../contexts/ToastContext'
import { getUsers, setUserAdmin } from '../../services/api'
import { queryKeys } from '../../services/queryKeys'
import type { User } from '../../types'
import { getErrorMessage } from '../../utils/errors'

const getName = (user: User) => `${user.first_name} ${user.last_name}`

export default function UsersPage() {
  const { user: me } = useAuth()
  const { showSuccess, showError } = useToast()
  const { get, page, setFilter, setPage } = useListParams()
  const search = get('search')

  const filters = { search: search || undefined, page }
  const users = useQuery({
    queryKey: queryKeys.admin.users(filters),
    queryFn: () => getUsers(filters),
    placeholderData: keepPreviousData,
    staleTime: 0,
  })

  const changeRole = useAdminMutation({
    mutationFn: ({ id, is_admin }: User) => setUserAdmin(id, !is_admin),
    onSuccess: (user) =>
      showSuccess(`${getName(user)} is ${user.is_admin ? 'now' : 'no longer'} an admin`),
    onError: (error) => showError(getErrorMessage(error, 'Could not change this user.')),
  })

  const handleChange = (user: User) => {
    const question = user.is_admin
      ? `Remove ${getName(user)} (${user.email}) as admin? They keep their account.`
      : `Make ${getName(user)} (${user.email}) an admin? They can then change everything in the shop and refund orders.`
    if (window.confirm(question)) changeRole.mutate(user)
  }

  return (
    <AdminPage title="Users">
      <div className="admin-controls">
        <SearchField
          label="Search name or email"
          value={search}
          onSearch={(text) => setFilter('search', text)}
        />
      </div>
      <AdminList
        query={users}
        items="users"
        emptyMessage="No users match your search"
        onPageChange={setPage}
      >
        {(items) => (
          <div className="admin-table-wrapper">
            <table className="admin-table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Role</th>
                  <th>
                    <span className="visually-hidden">Actions</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {items.map((user) => (
                  <tr key={user.id}>
                    <td>
                      {getName(user)}
                      <div className="admin-muted">{user.email}</div>
                    </td>
                    <td>
                      {user.is_admin ? <span className="badge confirmed">Admin</span> : 'Customer'}
                    </td>
                    <td className="admin-cell-number admin-cell-wide">
                      {user.id === me?.id ? (
                        'You'
                      ) : (
                        <button
                          onClick={() => handleChange(user)}
                          disabled={changeRole.isPending}
                          className="text-link"
                          aria-label={`${user.is_admin ? 'Remove' : 'Make'} ${getName(user)} ${user.is_admin ? 'as' : 'an'} admin`}
                        >
                          {user.is_admin ? 'Remove admin' : 'Make admin'}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </AdminList>
    </AdminPage>
  )
}
