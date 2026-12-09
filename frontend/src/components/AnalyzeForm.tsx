import { type FormEvent, useState } from 'react'
import { type AnalyzeResponse, type SourceType, api } from '../api/client'

interface Props {
  audioEnabled: boolean
  llmEnabled: boolean
  onResult: (res: AnalyzeResponse) => void
}

type Mode = 'paste' | 'upload'

const ACCEPT =
  '.txt,.eml,.wav,.mp3,.m4a,.ogg,.flac,.webm,.mp4,.aac,text/plain,message/rfc822,audio/*'

export function AnalyzeForm({ audioEnabled, llmEnabled, onResult }: Props) {
  const [mode, setMode] = useState<Mode>('paste')
  const [text, setText] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const [person, setPerson] = useState('')
  const [speaker, setSpeaker] = useState('')
  const [sourceType, setSourceType] = useState<SourceType>('auto')
  const [useLlm, setUseLlm] = useState(true)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const canSubmit = !loading && (mode === 'paste' ? text.trim().length > 0 : file !== null)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setLoading(true)
    setError(null)
    try {
      const opts = {
        person: person.trim() || undefined,
        speaker: speaker.trim() || undefined,
        use_llm: useLlm,
      }
      const res =
        mode === 'paste'
          ? await api.analyzeText({ text, source_type: sourceType, ...opts })
          : await api.analyzeFile(file!, opts)
      onResult(res)
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err))
    } finally {
      setLoading(false)
    }
  }

  return (
    <form className="card analyze-form" onSubmit={submit}>
      <div className="tabs" role="tablist">
        <button
          type="button"
          role="tab"
          aria-selected={mode === 'paste'}
          className={mode === 'paste' ? 'active' : ''}
          onClick={() => setMode('paste')}
        >
          Paste text
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={mode === 'upload'}
          className={mode === 'upload' ? 'active' : ''}
          onClick={() => setMode('upload')}
        >
          Upload file
        </button>
      </div>

      {mode === 'paste' ? (
        <>
          <label>
            Message, email or chat
            <textarea
              value={text}
              onChange={(e) => setText(e.target.value)}
              rows={8}
              placeholder={
                "Paste an email or a message…\n\nChats work too:\nAlice: I can't believe we won!\nBob: Honestly I'm exhausted."
              }
            />
          </label>
          <label>
            Content type
            <select
              value={sourceType}
              onChange={(e) => setSourceType(e.target.value as SourceType)}
            >
              <option value="auto">Auto-detect</option>
              <option value="text">Plain text</option>
              <option value="chat">Chat (Name: message)</option>
              <option value="email">Raw email (with headers)</option>
            </select>
          </label>
        </>
      ) : (
        <label>
          File (.txt, .eml, chat export{audioEnabled ? ', or audio: .wav .mp3 .m4a…' : ''})
          <input
            type="file"
            accept={ACCEPT}
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
          />
          {file && (
            <span className="muted">
              {file.name} · {(file.size / 1024).toFixed(0)} KB
            </span>
          )}
        </label>
      )}

      <div className="row">
        <label>
          Person
          <input
            value={person}
            onChange={(e) => setPerson(e.target.value)}
            placeholder="Whose mood? (optional for emails/chats)"
          />
        </label>
        <label>
          Chat speaker
          <input
            value={speaker}
            onChange={(e) => setSpeaker(e.target.value)}
            placeholder="Only this speaker (optional)"
          />
        </label>
      </div>

      {llmEnabled && (
        <label className="checkbox">
          <input type="checkbox" checked={useLlm} onChange={(e) => setUseLlm(e.target.checked)} />
          Use AI explanation (personal details are removed before sending)
        </label>
      )}

      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}

      <button type="submit" className="primary" disabled={!canSubmit}>
        {loading ? 'Analyzing… (first run loads models)' : 'Analyze mood'}
      </button>
    </form>
  )
}
