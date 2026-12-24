import type { ReactNode } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { AgentRow } from '@/components/discovery/AgentStage'
import { Eclipse } from '@/components/discovery/Eclipse'
import { TopicForm } from '@/components/discovery/TopicForm'
import { FlickeringGrid } from '@/components/ui/flickering-grid'
import { Highlighter } from '@/components/ui/highlighter'
import { EclipseMark, OutLink } from '@/components/ui/kit'
import { MagicCard } from '@/components/ui/magic-card'
import { Marquee } from '@/components/ui/marquee'
import { OrbitingCircles } from '@/components/ui/orbiting-circles'
import { Particles } from '@/components/ui/particles'
import { TextAnimate } from '@/components/ui/text-animate'
import recorded from '@/data/recordedTest.json'

const INNER_ORBIT = ['Neuroscience', 'Immunology', 'Epidemiology', 'Linguistics']
const OUTER_ORBIT = ['Oceanography', 'Ant colonies', 'Music theory', 'Seismology', 'Archaeology', 'Astrophysics']
const FIELDS = [
  'evolutionary biology', 'fluid dynamics', 'mycology', 'behavioral economics', 'plasma physics', 'structural architecture', 'psycholinguistics',
  'coral reefs', 'cryptography', 'climate dynamics', 'polymer science', 'sleep neurobiology', 'information theory', 'power grids',
]

const gutter = 'px-5 sm:px-10 lg:px-16'

const Pill = ({ children }: { children: ReactNode }) => (
  <span className="whitespace-nowrap rounded-full border bg-card px-3.5 py-1.5 text-sm text-muted-foreground">{children}</span>
)

export function Landing() {
  const navigate = useNavigate()
  const start = (topic: string, year: number | null) => {
    const params = new URLSearchParams({ topic })
    if (year) params.set('year', String(year))
    navigate(`/dashboard?${params}`)
  }

  const first = recorded.results[0]
  const passed = recorded.results.filter((r) => r.passed).length
  const missed = recorded.results.find((r) => !r.passed)

  return (
    <div className="min-h-screen overflow-x-clip">
      <div className="relative">
        <Particles className="absolute inset-0" quantity={90} ease={70} staticity={60} color="#b8b8b8" />
        <nav className={`relative flex items-center justify-between py-5 ${gutter}`} aria-label="Main">
          <Link to="/" className="flex items-center gap-2.5 font-display text-2xl font-medium">
            <EclipseMark className="h-7" /> Invenio
          </Link>
          <div className="flex items-center gap-6 font-medium">
            <Link to="/time-test" className="hidden text-muted-foreground hover:text-foreground sm:block">The 1955 test</Link>
            <Link to="/dashboard" className="btn btn-plain">Open the app</Link>
          </div>
        </nav>

        <section className={`relative grid items-center gap-x-14 gap-y-10 pb-20 pt-6 lg:grid-cols-2 lg:pb-28 lg:pt-12 ${gutter}`}>
          <div className="min-w-0">
            <TextAnimate as="h1" animation="blurInUp" by="word" once className="text-[clamp(2.5rem,5vw,4.6rem)] leading-[1.05]">
              Someone in another field already solved your problem
            </TextAnimate>
            <p className="mt-6 max-w-xl text-lg text-muted-foreground">
              Enter one research topic. Five agents search the other sciences for the same problem, and show you the new field that could grow
              where the two overlap.
            </p>
            <div className="mt-9"><TopicForm initialTopic="machine learning" initialYear={1955} onSubmit={start} /></div>
          </div>
          <Eclipse topic="Machine learning" topicNote="in 1955" field="Neuroscience" result="Neural networks" />
        </section>
      </div>

      <main>
        <section className={`ember-edge bg-card py-20 lg:py-28 ${gutter}`}>
          <div className="mx-auto grid max-w-[84rem] gap-14 lg:grid-cols-[1.1fr_1fr]">
            <div>
              <h2 className="text-4xl sm:text-5xl">We hid everything after 1955 and asked about machine learning</h2>
              <p className="mt-6 text-xl leading-relaxed text-muted-foreground">
                It ranked{' '}
                <span className="text-foreground">
                  <Highlighter action="underline" color="#d9824f" strokeWidth={2} isView iterations={1}>neuroscience first</Highlighter>
                </span>
                , three years before the perceptron started the field of neural networks. It got there from papers like these, all real and all printed by 1955.
              </p>
              <p className="mt-6 text-lg text-muted-foreground">
                We tried {recorded.results.length} such moments and it found {passed}.{' '}
                {missed && <>It missed {missed.case.breakthrough.toLowerCase()}. </>}
                <Link to="/time-test" className="link">See every result, and why to read them with care</Link>
              </p>
            </div>
            <MagicCard className="self-center rounded-3xl" gradientSize={320} gradientColor="#262626" gradientFrom="#e0925c" gradientTo="#b9483a">
              <ul className="px-6 py-2">
                {first.evidence.map((p) => (
                  <li key={p.url} className="grid grid-cols-[4rem_1fr] items-baseline gap-4 border-t py-5 first:border-t-0">
                    <span className="font-display text-xl font-medium tabular-nums text-muted-foreground">{p.year}</span>
                    <OutLink href={p.url}>{p.title}</OutLink>
                  </li>
                ))}
              </ul>
            </MagicCard>
          </div>
        </section>

        <section className={`py-20 lg:py-28 ${gutter}`}>
          <div className="mx-auto max-w-[84rem]">
            <h2 className="max-w-3xl text-4xl sm:text-5xl">Five agents, and the last one tries to prove the others wrong</h2>
            <div className="mt-14"><AgentRow /></div>
          </div>
        </section>

        <section className={`mx-auto grid max-w-[90rem] items-center gap-10 pb-20 lg:grid-cols-2 lg:pb-28 ${gutter}`}>
          <div className="relative mx-auto h-[36rem] w-full max-w-[40rem] max-sm:h-[21rem]" aria-hidden="true">
            <div className="absolute inset-0 grid place-items-center max-sm:scale-[0.56]">
              <div className="grid size-28 place-items-center rounded-full bg-own text-center font-display text-lg font-medium leading-tight text-own-foreground shadow-[0_0_60px_hsl(var(--ember-red)/0.3)]">
                Your topic
              </div>
              <OrbitingCircles radius={118} duration={50} iconSize={110}>{INNER_ORBIT.map((f) => <Pill key={f}>{f}</Pill>)}</OrbitingCircles>
              <OrbitingCircles radius={248} duration={80} iconSize={110} reverse>{OUTER_ORBIT.map((f) => <Pill key={f}>{f}</Pill>)}</OrbitingCircles>
            </div>
          </div>
          <div>
            <h2 className="text-4xl sm:text-5xl">It reads the shelves you never walk past</h2>
            <p className="mt-5 max-w-xl text-lg text-muted-foreground">
              Your field cites itself. The agents start from the problem instead of the keywords, so an ant trail and a delivery route can turn out
              to be the same question.
            </p>
          </div>
        </section>

        <section className="border-y py-8 [mask-image:linear-gradient(90deg,transparent,#000_15%,#000_85%,transparent)]" aria-label="More fields it searches">
          <Marquee pauseOnHover className="font-display text-3xl font-medium text-muted-foreground [--duration:70s] [--gap:3.5rem] sm:text-4xl" repeat={3}>
            {FIELDS.map((f) => <span key={f}>{f}</span>)}
          </Marquee>
        </section>

        <section className={`relative overflow-hidden py-24 lg:py-32 ${gutter}`}>
          <FlickeringGrid
            className="absolute inset-0 [mask-image:radial-gradient(60%_90%_at_80%_100%,#000,transparent)]"
            squareSize={3} gridGap={7} color="#d9824f" maxOpacity={0.28} flickerChance={0.12}
          />
          <div className="relative mx-auto flex max-w-[84rem] flex-wrap items-end justify-between gap-8">
            <div className="max-w-2xl">
              <h2 className="text-4xl sm:text-5xl">Every idea arrives with a way to kill it</h2>
              <p className="mt-5 text-lg text-muted-foreground">
                You get the papers it rests on, the first experiment to run, and the result that would prove it wrong. Fields that were rejected
                are listed with the reason. It works without an AI key; adding one turns suggestions into written predictions.
              </p>
            </div>
            <Link to="/dashboard" className="btn btn-primary min-h-14 px-8 text-lg">Explore a topic</Link>
          </div>
        </section>
      </main>

      <footer className={`flex flex-wrap items-center justify-between gap-4 border-t py-8 text-[15px] text-muted-foreground ${gutter}`}>
        <span>Papers come from OpenAlex, Europe PMC, Crossref and arXiv.</span>
        <Link to="/settings" className="link">Settings</Link>
      </footer>
    </div>
  )
}
