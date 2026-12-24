import { InfoPage, InfoPoints } from '../components/InfoPage'

const BENEFITS = [
  {
    title: 'Personalized Service',
    text: 'Get one-on-one assistance from our vintage experts',
  },
  { title: 'Exclusive Access', text: 'View items not yet listed online and special collections' },
  { title: 'Expert Guidance', text: 'Learn about the history and authenticity of each piece' },
]

export default function AppointmentsPage() {
  return (
    <InfoPage title="Showroom Appointments">
      <p>
        Visit our showroom to see our vintage collection in person. Schedule an appointment for a
        personalized shopping experience.
      </p>
      <h2>Why Schedule an Appointment?</h2>
      <InfoPoints points={BENEFITS} />
      <h2>Schedule Your Visit</h2>
      <p>
        Contact us to book your showroom appointment. We're here to help you find the perfect
        vintage piece.
      </p>
    </InfoPage>
  )
}
