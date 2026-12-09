import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { AnalyzeForm } from '../components/AnalyzeForm'

function mockFetch(status: number, body: unknown) {
  const fn = vi.fn().mockResolvedValue({ ok: status < 400, status, json: async () => body })
  vi.stubGlobal('fetch', fn)
  return fn
}

describe('AnalyzeForm', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('disables submit until text is entered', async () => {
    render(<AnalyzeForm audioEnabled llmEnabled={false} onResult={() => {}} />)
    const submit = screen.getByRole('button', { name: /analyze mood/i })
    expect(submit).toBeDisabled()
    await userEvent.type(screen.getByRole('textbox', { name: /message/i }), 'hello')
    expect(submit).toBeEnabled()
  })

  it('posts text and passes the response up', async () => {
    const fetchMock = mockFetch(200, { analyses: [], speakers: [], skipped: [] })
    const onResult = vi.fn()
    render(<AnalyzeForm audioEnabled llmEnabled onResult={onResult} />)

    await userEvent.type(screen.getByRole('textbox', { name: /message/i }), 'I am happy')
    await userEvent.type(screen.getByRole('textbox', { name: /^person/i }), 'Me')
    await userEvent.click(screen.getByRole('button', { name: /analyze mood/i }))

    expect(fetchMock).toHaveBeenCalledWith(
      '/api/analyze/text',
      expect.objectContaining({ method: 'POST' }),
    )
    const body = JSON.parse(fetchMock.mock.calls[0][1].body)
    expect(body).toMatchObject({ text: 'I am happy', person: 'Me', source_type: 'auto', use_llm: true })
    expect(onResult).toHaveBeenCalled()
  })

  it('shows API error details', async () => {
    mockFetch(422, { detail: 'Please enter whose mood this is (person name).' })
    render(<AnalyzeForm audioEnabled llmEnabled={false} onResult={() => {}} />)
    await userEvent.type(screen.getByRole('textbox', { name: /message/i }), 'hi')
    await userEvent.click(screen.getByRole('button', { name: /analyze mood/i }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Please enter whose mood')
  })
})
