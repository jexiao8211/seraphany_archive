/** The name on the browser tab. A page without one is just called "Seraphany Archive". */
export default function PageTitle({ children }: { children: string }) {
  return <title>{`${children} – Seraphany Archive`}</title>
}
