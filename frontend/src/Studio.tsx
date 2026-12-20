import { useEffect } from "react"
import { useMutation, useQuery } from "@tanstack/react-query"
import {
  AudioLines, Check, ChevronRight, Cpu, Download, HardDrive,
  LibraryBig, ListMusic, LoaderCircle, X, type LucideIcon,
} from "lucide-react"
import { active, api, disk, type SystemInfo } from "./api"
import { Books } from "./Books"
import { ProjectPage } from "./ProjectPage"
import { Jobs } from "./Jobs"

import { ErrorNotice, Loading, libraryUrl, projectUrl, queueUrl, systemUrl } from "./common"

const nav: [string, string, LucideIcon][] = [
  [libraryUrl, "Library", LibraryBig],
  [queueUrl, "Job queue", ListMusic],
  [systemUrl, "System", Cpu],
]

export function Studio() {
  const query = new URLSearchParams(window.location.search)
  const book = query.get("book")
  const view = query.get("view")
  const library = useQuery({ queryKey: ["library"], queryFn: api.library })
  const system = useQuery({ queryKey: ["system"], queryFn: api.system, refetchInterval: 10_000 })
  const jobs = useQuery({
    queryKey: ["jobs"], queryFn: api.jobs,
    refetchInterval: ({ state }) => state.data?.some(j => active(j.state)) ? 1800 : 12_000,
  })
  const running = jobs.data?.filter(j => active(j.state)) ?? []
  const info = system.data
  const page = book ? projectUrl(book) : view === "queue" ? queueUrl : view === "system" ? systemUrl : libraryUrl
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
          : page === systemUrl ? <SystemPage info={info} error={system.error} />
          : library.data ? <Books library={library.data} refresh={library.refetch} /> : library.isPending && <Loading />}
      </div>
    </main>
  </div>
}

const models = ["Qwen3-TTS-12Hz-1.7B-Base", "Qwen3-TTS-12Hz-1.7B-VoiceDesign", "whisper-base.en"]

function CheckRow({ label, ok }: { label: string; ok: boolean }) {
  return <div className="between checkrow">
    <span>{label}</span>
    {ok ? <span className="row green"><Check />Installed</span> : <span className="row amber"><X />Missing</span>}
  </div>
}

function VoiceSetup() {
  const setup = useQuery({
    queryKey: ["setup"], queryFn: api.setup, retry: false,
    refetchInterval: q => q.state.data?.state === "running" ? 2000 : false,
  })
  const install = useMutation({
    mutationFn: (mode: boolean | "repair") => mode === "repair" ? api.repair() : api.install(mode),
    onSettled: () => setup.refetch(),
  })
  const data = setup.data
  if (setup.isPending) return <Loading />
  if (!data && setup.error) return <div className="row wrap">
    <ErrorNotice error={setup.error} />
    <button onClick={() => setup.refetch()}>Check voice setup again</button>
  </div>
  if (!data?.available) return null
  const working = install.isPending || data.state === "running"
  const missing = models.some(name => !data.installed.includes(name))
  return <section className="panel stack">
    <div className="between"><h2>Voice generation setup</h2>{working && <LoaderCircle className="spin" />}</div>
    <div>
      <CheckRow label="Private GPU runtime" ok={data.runtime} />
      {models.map(name => <div key={name} className="between checkrow">
        <span>{name}</span>
        <span className={data.installed.includes(name) ? "green" : "amber"}>
          {data.verified.includes(name) ? "Loaded offline" : data.installed.includes(name) ? "Files verified"
            : data.damaged.includes(name) ? "Damaged or incompatible" : "Missing"}
        </span>
      </div>)}
    </div>
    <div><div className="label">Local models</div><code>{data.models}</code></div>
    {data.message && <p role="status" className={data.state === "failed" ? "notice error" : "notice"}>{data.message}</p>}
    <ErrorNotice error={setup.error || install.error} />
    {!working && data.runtime && <button onClick={() => install.mutate(false)}>
      {data.state === "failed" ? "Retry GPU check" : "Check GPU"}
    </button>}
    {!working && !missing && data.runtime && <button onClick={() => install.mutate(true)}>
      Verify offline model loading
    </button>}
    {!working && (missing || !data.runtime) && <>
      <p>Setup downloads several gigabytes over the internet. Keep Studio open until it finishes.</p>
      <div className="row wrap">
        {data.damaged.length > 0 && <button className="primary" onClick={() => {
          if (window.confirm("Download verified models and keep incompatible folders as backups alongside them?"))
            install.mutate("repair")
        }}>Repair models</button>}
        {missing && !data.damaged.length && <button className="primary" onClick={() => install.mutate(true)}>
          <Download />{data.runtime ? "Download missing models" : "Install runtime & models"}
        </button>}
        {!data.runtime && <button onClick={() => install.mutate(false)}><Download />Install runtime only</button>}
      </div>
    </>}
  </section>
}

function SystemPage({ info, error }: { info?: SystemInfo; error: Error | null }) {
  return <>
    <h1>System</h1>
    <ErrorNotice error={error} />
    {info && <div className="panel stats">
      <div><div className="label">Graphics</div><strong>{info.gpu?.name || "No GPU data"}</strong></div>
      <div><div className="label">GPU load</div><strong>{info.gpu ? info.gpu.usage + "%" : "—"}</strong></div>
      <div><div className="label">RAM</div><strong>{info.ram ? disk(info.ram) : "—"}</strong></div>
      <div><div className="label">Storage free</div><strong>{disk(info.free)}</strong></div>
    </div>}
    <VoiceSetup />
    {info && <section className="panel stack">
      <div><div className="label">Project folder</div><code>{info.root}</code></div>
      <h2>Environment · Python {info.python}</h2>
      <div>{Object.entries({...info.tools, ...info.modules}).map(([key, ok]) =>
        <CheckRow key={key} label={key === "flash_attn" ? "flash_attn (optional)" : key} ok={ok} />)}</div>
    </section>}
  </>
}
