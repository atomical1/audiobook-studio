import { CircleAlert, LoaderCircle } from "lucide-react"

export const libraryUrl = "/studio/"
export const queueUrl = "/studio/?view=queue"
export const settingsUrl = "/studio/?view=settings"
export const systemUrl = "/studio/?view=system"
export const trashUrl = "/studio/?view=trash"
export const projectUrl = (id: string) => "/studio/?book=" + encodeURIComponent(id)

export function ErrorNotice({ error }: { error: Error | null }) {
  if (!error) return null
  return <p role="alert" className="notice error"><CircleAlert />{error.message}</p>
}

export function Loading() {
  return <p role="status" className="row"><LoaderCircle className="spin" />Loading…</p>
}
