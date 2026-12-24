import { InfoPage, InfoPoints } from '../components/InfoPage'

const VALUES = [
  { title: 'Authenticity', text: 'Every item is carefully authenticated' },
  { title: 'Curation', text: 'We only offer items that meet our high standards' },
  {
    title: 'Customer Service',
    text: "Your satisfaction is our priority, and we're here to help you find the perfect piece",
  },
]

export default function AboutPage() {
  return (
    <InfoPage title="About Us">
      <h2>Our Story</h2>
      <p>
        Welcome to Seraphany Archive, your destination for rare archival treasures. We are
        passionate about curating unique pieces from fashion history and bringing them to new homes
        where they can be appreciated and loved once again.
      </p>
      <h2>Our Mission</h2>
      <p>
        Our mission is to preserve the beauty and craftsmanship of archival items while making them
        accessible to collectors, enthusiasts, and anyone who appreciates their timeless appeal.
      </p>
      <h2>What We Value</h2>
      <InfoPoints points={VALUES} />
    </InfoPage>
  )
}
