import { InfoPage, InfoPoints } from '../components/InfoPage'

const STEPS = [
  { title: '1. Browse Available Items', text: 'Explore our collection of rentable vintage items' },
  { title: '2. Contact Us', text: 'Reach out to discuss your rental needs and availability' },
  { title: '3. Pick Up & Return', text: 'Arrange pickup and return dates for your rental period' },
]

export default function RentalsPage() {
  return (
    <InfoPage title="Rentals">
      <p>
        Looking to rent vintage items for your special event or photoshoot? We offer a curated
        selection of vintage pieces available for rental.
      </p>
      <h2>How It Works</h2>
      <InfoPoints points={STEPS} />
      <h2>Interested in Renting?</h2>
      <p>Please contact us to discuss your rental needs and check availability.</p>
    </InfoPage>
  )
}
