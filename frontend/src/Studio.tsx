import { useEffect } from "react"
import { useQuery } from "@tanstack/react-query"
import {
  AudioLines, ChevronRight, Cpu, HardDrive,
  LibraryBig, ListMusic, Settings, type LucideIcon,
} from "lucide-react"
import { active, api, disk } from "./api"
import { Books } from "./Books"
import { ProjectPage } from "./ProjectPage"
import { Jobs } from "./Jobs"
import { SettingsPage } from "./Settings"

import { ErrorNotice, Loading, libraryUrl, projectUrl, queueUrl, settingsUrl, systemUrl, trashUrl } from "./common"

const nav: [string, string, LucideIcon][] = [
  [libraryUrl, "Library", LibraryBig],
  [queueUrl, "Job queue", ListMusic],
  [settingsUrl, "Settings", Settings],
]

export function Studio() {
  const query = new URLSearchParams(window.location.search)
  const book = query.get("book")
  const view = query.get("view")
  const library = useQuery({ queryKey: ["library"], queryFn: api.library })
  const preferences = useQuery({ queryKey: ["preferences"], queryFn: api.preferences })
  useEffect(() => {
    document.documentElement.classList.toggle("light", preferences.data?.theme === "light")
  }, [preferences.data?.theme])
  const system = useQuery({ queryKey: ["system"], queryFn: api.system, refetchInterval: 10_000 })
  const jobs = useQuery({
    queryKey: ["jobs"], queryFn: api.jobs,
    refetchInterval: ({ state }) => state.data?.some(j => active(j.state)) ? 1800 : 12_000,
  })
  const running = jobs.data?.filter(j => active(j.state)) ?? []
  const info = system.data
  const page = book ? projectUrl(book) : view === "queue" ? queueUrl : ["settings", "system", "trash"].includes(view ?? "") ? settingsUrl : libraryUrl
  const title = book ? library.data?.books.find(b => b.id === book)?.title || "Project" : nav.find(([url]) => page === url)?.[1]
  useEffect(() => { document.title = title + " • Audiobook Studio" }, [title])

  return <div className="studio">
    <aside>
      <a href={libraryUrl} className="brand"><span className="brand-icon"><AudioLines /></span>Audiobook Studio</a>
      <nav aria-label="Workspace">
        {nav.map(([url, label, Icon]) => <a key={url} href={url} aria-current={url === page ? "page" : undefined}>
          <Icon />{label}{url === queueUrl && running.length > 0 && <span className="count">{running.length}</span>}
        </a>)}
      </nav>
      <div className="projects">
        {!!library.data?.books.length && <div className="label">Projects</div>}
        <nav aria-label="Projects">
          {library.data?.books.map(b => <a key={b.id} href={projectUrl(b.id)} aria-current={book === b.id ? "page" : undefined}>
            <span className="dot" /><span className="truncate" title={b.title}>{b.title}</span>
          </a>)}
        </nav>
      </div>
      <a className="device" href={systemUrl}>
        <span className="row"><Cpu /><strong>{info?.gpu?.name || "System & GPU"}</strong></span>
        {info?.gpu
          ? <><progress aria-label="GPU memory used" max={info.gpu.total} value={info.gpu.used} />
            <small>{disk(info.gpu.used * 2 ** 20)} VRAM in use</small></>
          : <small>{system.isPending ? "Checking hardware…" : "Check voice setup"}</small>}
        {info && <span className="row"><HardDrive />{disk(info.free)} free</span>}
      </a>
    </aside>
    <main>
      <header className="topbar between">
        <div className="row truncate">
          <a href={libraryUrl}>{book ? "Library" : "Workspace"}</a>
          <ChevronRight /><span className="truncate">{title}</span>
        </div>
        <a href={queueUrl} className="row status">
          <span className={'dot ' + (jobs.isError ? 'danger' : 'green')} />
          {jobs.isError ? "Queue unavailable" : running.length ? running.length + " active" : "Local workspace"}
        </a>
      </header>
      <div className="content">
        {info?.queue_error && <p className="notice error" role="alert">{info.queue_error}</p>}
        {(jobs.error || library.error) && <div className="between wrap">
          <ErrorNotice error={jobs.error || library.error} />
          <button onClick={() => { jobs.refetch(); library.refetch() }}>Retry</button>
        </div>}
        {book ? <ProjectPage id={book} jobs={jobs.data ?? []} />
          : page === queueUrl ? jobs.data ? <Jobs jobs={jobs.data} /> : jobs.isPending && <Loading />
          : page === settingsUrl ? <SettingsPage section={view === "system" ? systemUrl : view === "trash" ? trashUrl : settingsUrl}
              library={library.data} info={info} error={system.error} />
          : library.data ? <Books library={library.data} refresh={library.refetch} /> : library.isPending && <Loading />}
      </div>
    </main>
  </div>
}
