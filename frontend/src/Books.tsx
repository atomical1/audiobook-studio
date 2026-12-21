import { useEffect, useRef, useState, type FormEvent } from "react"
import { useMutation } from "@tanstack/react-query"
import {
  ArrowRight, BookOpen, Cpu, FileText, FolderOpen,
  LibraryBig, Plus, RefreshCw, Search, Trash2, Upload, X,
} from "lucide-react"
import { api, type Library } from "./api"
import { ErrorNotice, projectUrl, systemUrl, trashUrl } from "./common"

function ImportBook({ close }: { close: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const submitted = useRef(false)
  const [paste, setPaste] = useState(false)
  const [message, setMessage] = useState("")
  const create = useMutation({
    mutationFn: api.import,
    onSuccess: result => {
      submitted.current = true
      window.location.assign(projectUrl(result.id))
    },
  })

  function hasDraft() {
    const fields = dialog.current?.querySelectorAll<HTMLInputElement | HTMLTextAreaElement>("input, textarea")
    return !submitted.current && Array.from(fields ?? []).some(field => field.value !== "")
  }

  function cancel() {
    if (!create.isPending && (!hasDraft() || window.confirm("Discard this book import?"))) close()
  }

  useEffect(() => {
    const el = dialog.current!
    function beforeUnload(event: BeforeUnloadEvent) {
      if (hasDraft()) event.preventDefault()
    }
    window.addEventListener("beforeunload", beforeUnload)
    el.showModal()
    return () => {
      window.removeEventListener("beforeunload", beforeUnload)
      el.close()
    }
  }, [])

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    if (paste && !String(data.get("text")).trim()) {
      setMessage("Enter some text to create a chapter.")
      return
    }
    setMessage("")
    create.mutate(data)
  }

  return <dialog aria-labelledby="import-title" ref={dialog} onCancel={e => {
    e.preventDefault()
    cancel()
  }}>
    <form className="stack" onSubmit={submit}>
      <div className="between">
        <h2 id="import-title">Import book</h2>
        <button type="button" className="icon" aria-label="Close import" disabled={create.isPending} onClick={cancel}><X /></button>
      </div>
      <div className="row">
        <button aria-pressed={!paste} disabled={create.isPending} type="button" onClick={() => { setPaste(false); setMessage(""); create.reset() }}>
          <Upload />From file
        </button>
        <button aria-pressed={paste} disabled={create.isPending} type="button" onClick={() => { setPaste(true); create.reset() }}>
          <FileText />Paste text
        </button>
      </div>
      <label>Book title {paste ? "" : "(optional)"}
        <input name="title" required={paste} maxLength={180} pattern={paste ? ".*\\S.*" : undefined}
          placeholder={paste ? "Give your project a title" : "Use the title from the book"} />
      </label>
      <label hidden={paste}>EPUB or Studio voice plan (.json)
        <input type="file" name="file" accept=".epub,.json" disabled={paste} required={!paste} />
      </label>
      <label hidden={!paste}>Manuscript
        <textarea rows={8} name="text" disabled={!paste} required={paste} placeholder="One paragraph per line" />
        <small>Creates a single chapter. Add more chapters from the editor.</small>
      </label>
      <ErrorNotice error={create.error} />
      {message && <p role="alert" className="notice error">{message}</p>}
      <button className="primary" disabled={create.isPending}>
        {create.isPending ? "Importing…" : "Create project"}<ArrowRight />
      </button>
    </form>
  </dialog>
}

export function Books({ library, refresh }: { library: Library; refresh: () => void }) {
  const [show, setShow] = useState(false)
  const [search, setSearch] = useState("")
  const folder = useMutation({ mutationFn: () => api.folder("books") })
  const trash = useMutation({ mutationFn: api.trash, onSuccess: () => refresh() })
  const add = useMutation({
    mutationFn: (key: string) => key === "existing" ? api.legacy() : api.shelf(key),
    onSuccess: result => window.location.assign(projectUrl(result.id)),
  })
  const empty = !library.books.length
  const found = library.books.filter(book => book.title.toLowerCase().includes(search.trim().toLowerCase()))
  const legacy = library.existing && !library.books.some(book => book.id === "existing")
  const button = <button className="primary" disabled={add.isPending} onClick={() => setShow(true)}><Plus />Import book</button>
  return <>
    <div className="between">
      <h1>Library</h1>
      <div className="row">
        {!!library.trash.length && <a href={trashUrl} className="btn"><Trash2 />Trash ({library.trash.length})</a>}
        {!empty && button}
      </div>
    </div>
    <ErrorNotice error={trash.error} />
    {empty ? <div className="panel hero">
      <div className="stack">
        <div className="label green">Audiobook Studio</div>
        <h2>{library.trash.length ? "Your library is empty" : "Create your first audiobook"}</h2>
        <p>Bring in a book or paste your manuscript, assign voices and build your narration chapter by chapter.</p>
        <div className="row wrap">{button}<a href={systemUrl} className="btn"><Cpu />Voice setup</a></div>
      </div>
    </div> : <>
      <div className="between wrap">
        <h2>Projects <span className="muted">{library.books.length}</span></h2>
        <label className="search"><Search />
          <input type="search" placeholder="Search library" aria-label="Search library" value={search} onChange={e => setSearch(e.target.value)} />
        </label>
      </div>
      <div className="books">
        {found.map(book => <article className="book panel" key={book.id}>
          <a className="row" href={projectUrl(book.id)}>
            <span className="spine"><BookOpen /></span>
            <div><h3>{book.title}</h3><small>{book.id === "existing" ? "Linked project" : "Local project"} · Revision {book.rev}</small></div>
          </a>
          <button className="icon trash" aria-label={"Move " + book.title + " to Trash"} title="Move to Trash"
            disabled={trash.isPending} onClick={() => {
              if (window.confirm("Move “" + book.title + "” to Trash? You can restore it in Settings. All files will be kept."))
                trash.mutate(book.id)
            }}><Trash2 /></button>
        </article>)}
        {!found.length && <p>No matching projects.</p>}
      </div>
    </>}
    <section className="stack">
      <div className="between wrap">
        <h2>Available to import</h2>
        <div className="row">
          {library.explorer && <button onClick={() => folder.mutate()}><FolderOpen />Books folder</button>}
          <button aria-label="Refresh library" title="Refresh library" onClick={refresh}><RefreshCw /></button>
        </div>
      </div>
      <ErrorNotice error={add.error || folder.error} />
      {legacy && <div className="between wrap panel">
        <span className="row"><LibraryBig />Existing voice plan & recordings</span>
        <button disabled={add.isPending} onClick={() => add.mutate("existing")}>Import existing project</button>
      </div>}
      {library.shelf.map(item => <div className="between wrap panel" key={item.key}>
        <span className="row"><FileText />{item.name} / {item.file}</span>
        <button disabled={add.isPending} onClick={() => add.mutate(item.key)}>Import</button>
      </div>)}
      {!library.shelf.length && !legacy && <p>Studio looks for EPUBs and script.json inside each subfolder of <code>books</code>.</p>}
      <small>Workspace folder · {library.root}</small>
    </section>
    {show && <ImportBook close={() => setShow(false)} />}
  </>
}
