import ContactForm from '../components/ContactForm'
import { InfoPage } from '../components/InfoPage'

export default function RentalsPage() {
  return (
    <InfoPage title="Rentals">
      <p>
        Need a vintage piece for an event or a photoshoot? Tell us which one and for how long, and
        we'll reply by email.
      </p>
      <h2>Ask about a rental</h2>
      <ContactForm topic="rental" />
    </InfoPage>
  )
}
