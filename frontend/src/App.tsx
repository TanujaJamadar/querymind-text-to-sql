import { useState } from 'react'
import {
  Activity, Bot, ChevronRight, Code2,
  Database, History, LayoutDashboard, Plus,
  Send, Settings, Sparkles, Table2, User, Zap
} from 'lucide-react'
import {
  startConversation,
  submitClarification,
  submitFollowUp,
  type QueryResponse,
} from './services/api'

const tables = ['customers', 'products', 'orders', 'order_items', 'payments']

type Message = {
  role: 'assistant' | 'user'
  text: string
  options?: string[]
}

type PendingClarification = {
  sessionId: string
  question: string
  options: string[]
}

function isRankingFollowUp(question: string): boolean {
  const value = question.trim().toLowerCase()

  return (
    /^(only|just|also|exclude|remove|include|filter|limit|what about|and|instead|rank by|sort by)\b/.test(value) ||
    /^(show|display)\s+(only|just)\b/.test(value) ||
    /^(top|first)\s+\d+\b/.test(value)
  )
}

function App() {
  const [messages, setMessages] = useState<Message[]>([
    {
      role: 'assistant',
      text: "Hi! I'm QueryMind, your intelligent database assistant. Ask me questions about your data in natural language."
    }
  ])
  const [question, setQuestion] = useState('')
  const [queryResponse, setQueryResponse] = useState<QueryResponse | null>(null)
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState('')
  const [activeTab, setActiveTab] = useState('Results')
  const [pendingClarification, setPendingClarification] =
    useState<PendingClarification | null>(null)
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null)
  const [hasActiveRankingContext, setHasActiveRankingContext] = useState(false)

  async function sendMessage() {
    const trimmed = question.trim()
    if (!trimmed || isLoading) return

    setMessages(current => [...current, { role: 'user', text: trimmed }])
    setQuestion('')
    setIsLoading(true)
    setError('')
    setPendingClarification(null)

    try {
      // Continue the active conversation when a ranking session exists.
      if (
        activeSessionId &&
        hasActiveRankingContext &&
        isRankingFollowUp(trimmed)
      ) {
        const response = await submitFollowUp(activeSessionId, trimmed)
        setQueryResponse(response.execution)

        const count =
          response.execution.row_count ??
          response.execution.results?.length ??
          0

        setMessages(current => [
          ...current,
          {
            role: 'assistant',
            text: `Follow-up understood! I've kept your previous ranking preference and updated the query. ${count} row(s) returned.`,
          },
        ])
        return
      }

      // Unrelated questions must not inherit the previous ranking context.
      setActiveSessionId(null)
      setHasActiveRankingContext(false)

      // Start a fresh conversation.
      setQueryResponse(null)
      const conversation = await startConversation(trimmed)
      const clarification = conversation.clarification

      if (clarification?.needs_clarification && clarification.questions.length > 0) {
        setActiveSessionId(conversation.session_id)
        setHasActiveRankingContext(false)
        const firstQuestion = clarification.questions[0]

        setPendingClarification({
          sessionId: conversation.session_id,
          question: firstQuestion.question,
          options: firstQuestion.options ?? [],
        })

        setMessages(current => [
          ...current,
          {
            role: 'assistant',
            text: firstQuestion.question,
            options: firstQuestion.options ?? [],
          },
        ])
      } else {
        // This version only retains sessions for clarified product rankings.
        setActiveSessionId(null)

        // Reuse the result from /query. Do not interpret the same question twice.
        const response = conversation.execution

        if (!response) {
          throw new Error("The query was not executed. Please try again.")
        }

        setQueryResponse(response)

        const count = response.row_count ?? response.results?.length ?? 0
        setMessages(current => [
          ...current,
          {
            role: 'assistant',
            text: `Query executed successfully! ${count} row(s) returned.`,
          },
        ])
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Something went wrong'
      setError(message)
      setMessages(current => [
        ...current,
        { role: 'assistant', text: `I couldn't process your query: ${message}` },
      ])
    } finally {
      setIsLoading(false)
    }
  }

  async function handleClarification(answer: string) {
    if (!pendingClarification || isLoading) return

    const sessionId = pendingClarification.sessionId

    setMessages(current => [...current, { role: 'user', text: answer }])
    setPendingClarification(null)
    setIsLoading(true)
    setError('')

    try {
      const response = await submitClarification(sessionId, answer)

      if (!response.accepted) {
        throw new Error(response.detail || 'The clarification answer was not accepted.')
      }

      if (response.execution) {
        const analysis = response.analysis ?? {}
        const supportsFollowUp =
          analysis.target_entity === 'products' &&
          ['total_spending', 'number_of_orders'].includes(
            String(analysis.ranking_metric)
          )

        setActiveSessionId(supportsFollowUp ? sessionId : null)
        setHasActiveRankingContext(supportsFollowUp)
        setQueryResponse(response.execution)

        const count =
          response.execution.row_count ??
          response.execution.results?.length ??
          0

        setMessages(current => [
          ...current,
          {
            role: 'assistant',
            text: `Thanks for clarifying! I've generated and executed the SQL query. ${count} row(s) returned.`,
          },
        ])
      } else if (response.pending_questions?.length) {
        const nextQuestion = response.pending_questions[0]

        setPendingClarification({
          sessionId,
          question: nextQuestion.question,
          options: nextQuestion.options ?? [],
        })

        setMessages(current => [
          ...current,
          {
            role: 'assistant',
            text: nextQuestion.question,
            options: nextQuestion.options ?? [],
          },
        ])
      } else {
        setMessages(current => [
          ...current,
          { role: 'assistant', text: 'Your clarification was received.' },
        ])
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Something went wrong'
      setError(message)
      setMessages(current => [
        ...current,
        { role: 'assistant', text: `I couldn't process that answer: ${message}` },
      ])
    } finally {
      setIsLoading(false)
    }
  }

  const columns = queryResponse?.columns?.length
    ? queryResponse.columns
    : queryResponse?.results?.[0]
      ? Object.keys(queryResponse.results[0])
      : []

  const rowCount = queryResponse?.row_count ?? queryResponse?.results?.length ?? 0
  const generatedSQL = queryResponse?.generated_sql ?? ''

  return (
    <div className="min-h-screen bg-[#090d16] text-slate-200">
      <div className="flex min-h-screen">

        <aside className="hidden w-64 shrink-0 flex-col border-r border-slate-800 bg-[#0c111d] p-5 lg:flex">
          <div className="mb-9 flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-500/15 text-indigo-400">
              <Database size={22} />
            </div>
            <div>
              <h1 className="text-lg font-bold text-white">QueryMind</h1>
              <p className="text-xs text-slate-500">Intelligent Text-to-SQL</p>
            </div>
          </div>

          <button
            onClick={() => {
              setMessages([{ role: 'assistant', text: "Hi! I'm QueryMind. Ask me anything about your database." }])
              setQueryResponse(null)
              setPendingClarification(null)
              setActiveSessionId(null)
              setHasActiveRankingContext(false)
              setQuestion('')
              setError('')
            }}
            className="mb-7 flex items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-3 text-sm font-semibold text-white hover:bg-indigo-500"
          >
            <Plus size={17} /> New conversation
          </button>

          <p className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-500">Workspace</p>

          <nav className="space-y-1">
            {[
              { name: 'Workspace', icon: LayoutDashboard },
              { name: 'Chat History', icon: History },
              { name: 'Query Activity', icon: Activity }
            ].map(({ name, icon: Icon }) => (
              <button key={name} className="flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-sm text-slate-400 hover:bg-slate-800 hover:text-white">
                <Icon size={17} /> {name}
              </button>
            ))}
          </nav>

          <div className="mb-3 mt-9 flex items-center justify-between">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Database explorer</p>
            <ChevronRight size={15} />
          </div>

          <div className="mb-3 flex items-center gap-2 rounded-lg bg-slate-800/50 px-3 py-2 text-xs text-slate-400">
            <Database size={15} className="text-emerald-400" />
            PostgreSQL
            <span className="ml-auto h-2 w-2 rounded-full bg-emerald-400" />
          </div>

          {tables.map(table => (
            <div key={table} className="flex items-center gap-2 rounded-lg px-2 py-2 text-xs text-slate-300">
              <Table2 size={15} className="text-indigo-400" />
              {table}
            </div>
          ))}

          <div className="mt-auto border-t border-slate-800 pt-4">
            <button className="flex items-center gap-3 px-3 py-2 text-sm text-slate-400">
              <Settings size={17} /> Settings
            </button>
            <div className="mt-3 flex items-center gap-3 rounded-lg bg-slate-800/50 p-3">
              <User size={20} className="text-indigo-300" />
              <div>
                <p className="text-sm text-white">Developer</p>
                <p className="text-xs text-slate-500">Personal workspace</p>
              </div>
            </div>
          </div>
        </aside>

        <main className="flex min-w-0 flex-1 flex-col">
          <header className="flex h-[70px] shrink-0 items-center justify-between border-b border-slate-800 px-5 md:px-7">
            <div>
              <div className="flex items-center gap-2 text-sm text-slate-400">
                Workspace <ChevronRight size={14} />
                <span className="text-white">New Query</span>
              </div>
              <p className="mt-1 text-xs text-slate-500">Ask questions. Discover insights.</p>
            </div>
            <div className="flex items-center gap-2 rounded-full border border-emerald-500/20 bg-emerald-500/10 px-3 py-1.5">
              <span className="h-2 w-2 rounded-full bg-emerald-400" />
              <span className="text-xs text-emerald-300">Backend API</span>
            </div>
          </header>

          <div className="grid flex-1 grid-cols-1 xl:grid-cols-[minmax(340px,0.85fr)_minmax(480px,1.35fr)]">

            <section className="flex min-h-[650px] flex-col border-b border-slate-800 xl:border-b-0 xl:border-r">
              <div className="flex items-center gap-3 border-b border-slate-800 px-5 py-4">
                <div className="rounded-lg bg-indigo-500/15 p-2 text-indigo-400"><Bot size={19} /></div>
                <div>
                  <h2 className="text-sm font-semibold text-white">AI Assistant</h2>
                  <p className="text-xs text-slate-500">Natural language to SQL</p>
                </div>
              </div>

              <div className="flex-1 space-y-6 overflow-y-auto p-5">
                {messages.map((message, index) => (
                  <div key={index} className={`flex gap-3 ${message.role === 'user' ? 'flex-row-reverse' : ''}`}>
                    <div className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${message.role === 'assistant' ? 'bg-indigo-500/15 text-indigo-400' : 'bg-slate-700 text-white'}`}>
                      {message.role === 'assistant' ? <Sparkles size={16} /> : <User size={16} />}
                    </div>
                    <div className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-6 ${message.role === 'assistant' ? 'rounded-tl-sm border border-slate-800 bg-[#111827] text-slate-300' : 'rounded-tr-sm bg-indigo-600 text-white'}`}>
                      {message.text}
                      {message.options && message.options.length > 0 && (
                        <div className="mt-3 flex flex-wrap gap-2">
                          {message.options.map(option => (
                            <button
                              key={option}
                              onClick={() => void handleClarification(option)}
                              disabled={
                                isLoading ||
                                !pendingClarification ||
                                pendingClarification.options.length === 0
                              }
                              className="rounded-lg border border-indigo-500/40 bg-indigo-500/10 px-3 py-2 text-xs font-medium text-indigo-200 transition hover:border-indigo-400 hover:bg-indigo-500/20 disabled:cursor-not-allowed disabled:opacity-40"
                            >
                              {option}
                            </button>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                ))}

                {isLoading && (
                  <div className="flex items-center gap-2 text-sm text-indigo-300">
                    <Sparkles size={16} className="animate-pulse" />
                    QueryMind is analyzing your question...
                  </div>
                )}
              </div>

              <div className="border-t border-slate-800 p-4">
                <p className="mb-3 text-xs text-slate-500">Try asking a question</p>
                <div className="mb-3 flex flex-wrap gap-2">
                  {['Count all customers', 'Show products below 2000'].map(suggestion => (
                    <button key={suggestion} onClick={() => setQuestion(suggestion)} className="rounded-lg border border-slate-700 px-3 py-2 text-xs text-slate-400 hover:border-indigo-500 hover:text-indigo-300">
                      {suggestion}
                    </button>
                  ))}
                </div>

                <form onSubmit={event => { event.preventDefault(); void sendMessage() }} className="flex items-center gap-2 rounded-xl border border-slate-700 bg-[#111827] p-2 focus-within:border-indigo-500">
                  <input
                    value={question}
                    onChange={event => setQuestion(event.target.value)}
                    placeholder={isLoading ? 'QueryMind is thinking...' : 'Ask your database anything...'}
                    disabled={isLoading}
                    className="min-w-0 flex-1 bg-transparent px-2 py-2 text-sm text-white outline-none placeholder:text-slate-600"
                  />
                  <button type="submit" disabled={!question.trim() || isLoading} className="rounded-lg bg-indigo-600 p-2.5 text-white hover:bg-indigo-500 disabled:opacity-40">
                    <Send size={17} />
                  </button>
                </form>
                <p className="mt-2 text-center text-[10px] text-slate-600">Review generated SQL before use.</p>
              </div>
            </section>

            <section className="flex min-w-0 flex-col bg-[#0b101b]">
              <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
                <div className="flex items-center gap-2">
                  <Code2 size={18} className="text-indigo-400" />
                  <h2 className="text-sm font-semibold text-white">Query workspace</h2>
                </div>
                <span className="rounded-md bg-emerald-500/10 px-2.5 py-1 text-xs text-emerald-400">Read-only SQL</span>
              </div>

              <div className="p-5">
                <div className="mb-3 flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Code2 size={15} className="text-indigo-400" />
                    <span className="text-xs font-medium text-slate-300">Generated SQL</span>
                    <span className="rounded bg-slate-800 px-2 py-0.5 text-[10px] text-slate-500">PostgreSQL</span>
                  </div>
                  <button
                    onClick={() => navigator.clipboard?.writeText(generatedSQL)}
                    disabled={!generatedSQL}
                    className="text-xs text-slate-500 hover:text-white disabled:opacity-40"
                  >
                    Copy SQL
                  </button>
                </div>

                <div className="min-h-32 overflow-x-auto rounded-xl border border-slate-800 bg-[#080d16] p-5">
                  <pre className="whitespace-pre-wrap font-mono text-sm leading-7 text-emerald-300">
                    {generatedSQL || '-- Your generated SQL will appear here'}
                  </pre>
                </div>

                <div className="mt-3 flex flex-wrap items-center gap-3 text-xs">
                  {queryResponse?.validation !== undefined && (
                    <span className="flex items-center gap-1.5 text-emerald-400">
                      <Zap size={14} /> SQL validated
                    </span>
                  )}
                  {queryResponse?.parameters && (
                    <span className="text-slate-500">
                      Parameters: {JSON.stringify(queryResponse.parameters)}
                    </span>
                  )}
                  {error && <span className="text-red-400">{error}</span>}
                </div>
              </div>

              <div className="flex-1 border-t border-slate-800">
                <div className="flex items-center justify-between border-b border-slate-800 px-5">
                  <div className="flex gap-5">
                    {['Results', 'Explanation'].map(tab => (
                      <button key={tab} onClick={() => setActiveTab(tab)} className={`border-b-2 py-4 text-xs font-medium ${activeTab === tab ? 'border-indigo-500 text-indigo-300' : 'border-transparent text-slate-500 hover:text-white'}`}>
                        {tab}
                      </button>
                    ))}
                  </div>
                  <span className="text-xs text-slate-500">
                    {queryResponse ? `${rowCount} rows returned` : 'No query executed'}
                  </span>
                </div>

                {activeTab === 'Results' ? (
                  <div className="overflow-x-auto p-5">
                    <div className="mb-4 flex items-center justify-between">
                      <div>
                        <p className="text-sm font-medium text-white">Query results</p>
                        <p className="mt-1 text-xs text-slate-500">{queryResponse ? 'Database response' : 'Waiting for your question'}</p>
                      </div>
                    </div>

                    {queryResponse?.results && queryResponse.results.length > 0 ? (
                      <table className="w-full min-w-[450px] border-collapse text-left text-xs">
                        <thead>
                          <tr className="border-b border-slate-800 text-slate-500">
                            {columns.map(column => <th key={column} className="px-3 py-3 font-medium">{column}</th>)}
                          </tr>
                        </thead>
                        <tbody>
                          {queryResponse.results.map((row, index) => (
                            <tr key={index} className="border-b border-slate-800/70 hover:bg-slate-800/30">
                              {columns.map(column => (
                                <td key={column} className="px-3 py-4 text-slate-300">{String(row[column] ?? 'NULL')}</td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    ) : (
                      <p className="py-8 text-center text-sm text-slate-500">
                        {queryResponse ? 'No result rows returned.' : 'Ask a question to see database results here.'}
                      </p>
                    )}
                  </div>
                ) : (
                  <div className="p-6">
                    <div className="mb-3 flex items-center gap-2 text-sm font-medium text-white">
                      <Sparkles size={16} className="text-indigo-400" />
                      Query explanation
                    </div>
                    <p className="text-sm leading-7 text-slate-400">
                      {generatedSQL
                        ? `QueryMind generated and executed this SQL query. PostgreSQL returned ${rowCount} row(s).`
                        : 'The explanation of your query will appear here after execution.'}
                    </p>
                  </div>
                )}
              </div>

              <footer className="flex items-center justify-between border-t border-slate-800 px-5 py-3 text-[10px] text-slate-600">
                <span className="flex items-center gap-2"><Database size={12} /> QueryMind · PostgreSQL</span>
                <span>React + TypeScript</span>
              </footer>
            </section>
          </div>
        </main>
      </div>
    </div>
  )
}

export default App
