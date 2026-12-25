import ContactForm from '../components/ContactForm'
import { InfoPage } from '../components/InfoPage'

export default function AppointmentsPage() {
  return (
    <InfoPage title="Showroom">
      <p>See the collection in person, by appointment. We'll reply by email to agree on a time.</p>
      <h2>Ask for a visit</h2>
      <ContactForm topic="appointment" />
    </InfoPage>
  )
}
