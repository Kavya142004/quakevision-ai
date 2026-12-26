import { Link } from "react-router-dom";
import { BeforeAfter } from "../components/BeforeAfter";
import { Brand } from "../components/Brand";
import { Seismogram } from "../components/Seismogram";
import { buttonClass, cx } from "../components/ui";
import { useAuth } from "../lib/auth";
import example from "../lib/example-recording.json";

export function LandingPage() {
  const { user } = useAuth();
  return (
    <div className="min-h-dvh bg-surface">
      <div className="bg-[#1a1530] text-[#f1eefb]">
        <header className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-5 py-5">
          <Brand />
          <nav className="flex items-center gap-2">
            {user ? (
              <Link to="/app" className={buttonClass()}>
                Open dashboard
              </Link>
            ) : (
              <>
                <Link
                  to="/login"
                  className="rounded-control px-4 py-2 font-semibold hover:bg-[#352b58]"
                >
                  Sign in
                </Link>
                <Link
                  to="/register"
                  className={cx(buttonClass(), "max-sm:hidden")}
                >
                  Create account
                </Link>
              </>
            )}
          </nav>
        </header>
        <section className="mx-auto grid max-w-6xl items-center gap-12 px-5 pt-8 pb-16 lg:grid-cols-[1fr_1.15fr] lg:pb-20">
          <div>
            <h1 className="text-5xl leading-[1.04] font-extrabold sm:text-6xl">
              How strong was it, and what fell down?
            </h1>
            <p className="mt-6 max-w-lg text-xl text-[#d5cfea]">
              QuakeVision estimates the magnitude from the first 25 seconds of
              shaking and finds destroyed buildings in satellite pictures.
            </p>
            <Link
              to={user ? "/app/damage" : "/register"}
              className={cx(buttonClass(), "mt-8 h-13 px-7 text-lg")}
            >
              Open the damage map
            </Link>
          </div>
          <BeforeAfter />
        </section>
      </div>
      <main className="mx-auto max-w-6xl space-y-20 px-5 py-16">
        <section className="grid items-center gap-x-14 gap-y-8 lg:grid-cols-[1.4fr_1fr]">
          <figure>
            <Seismogram
              plot={example.plot as [number, number][]}
              label={`Recording of the station ${example.station}`}
              className="h-56 w-full"
            />
            <figcaption className="mt-3 text-muted">
              Station {example.station}, {Math.round(example.distance)} km away
              from an earthquake of magnitude {example.official}. The network
              says {example.magnitude.toFixed(1)}.
            </figcaption>
          </figure>
          <div>
            <h2 className="text-4xl font-bold">Listens to the ground</h2>
            <p className="mt-4 text-lg">
              Pick an earthquake of the last weeks in Southern California. The
              app loads the original recordings of up to five stations, and a
              small neural network answers with a magnitude. Next to it you see
              what the seismologists calculated.
            </p>
          </div>
        </section>
        <section className="grid items-center gap-x-14 gap-y-8 lg:grid-cols-[1fr_1.4fr]">
          <div>
            <h2 className="text-4xl font-bold">Compares before and after</h2>
            <p className="mt-4 text-lg">
              A second network looks at every building twice. The map shows
              which ones are probably destroyed and where the most of them are,
              so a rescue team knows where to go first. People check the answers
              and have the last word.
            </p>
          </div>
          <div className="grid grid-cols-2 gap-4">
            <img
              src="/example-before.jpg"
              alt="A building before the earthquake"
              className="w-full rounded-card"
            />
            <img
              src="/example-after.jpg"
              alt="The same building after the earthquake, collapsed"
              className="w-full rounded-card"
            />
          </div>
        </section>
        <footer className="border-t border-line pt-8 text-sm text-muted">
          <p className="max-w-prose">
            A student project, not an official warning system. Satellite
            pictures: Maxar Open Data (CC BY-NC 4.0). Buildings: OpenStreetMap
            contributors (ODbL). Recordings: SCEDC, doi:10.7909/C3WD3xH1.
          </p>
        </footer>
      </main>
    </div>
  );
}
