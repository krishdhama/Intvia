/** `/privacy`, `/about` and the 404 page (static; SITEMAP §2). */
import { Heading, Page } from "../components/layout";
import { Button, Card } from "../components/ui";
import { navigate } from "../lib/router";
import { LEVELS } from "../setup/validate";

export function Privacy() {
  return (
    <Page>
      <Card className="mx-auto max-w-3xl">
        <Heading title="Privacy" sub="What we collect, where it goes and when it is deleted." />
        <ul className="list-disc space-y-3 pl-5 text-sm">
          <li><strong>What we collect:</strong> your resume, the job description, your level, your spoken or typed answers, and simple body-language numbers (for example, eye-contact share).</li>
          <li><strong>Where it goes:</strong> our server (Render, with a Neon Postgres database) and Cloudflare Workers AI, which runs the speech, question and voice models. Nothing else.</li>
          <li><strong>Video:</strong> your camera video never leaves your browser.</li>
          <li><strong>Speech recognition in your browser runs on your device.</strong></li>
          <li><strong>When it is deleted:</strong> resume text and interviewer audio when your report is ready; the report and transcript after 24 hours, or right away with &quot;Delete my data now&quot;.</li>
          <li><strong>No accounts:</strong> we don&apos;t ask who you are and keep no history. Your network address is stored only as a daily one-way hash for the free-use limit.</li>
        </ul>
      </Card>
    </Page>
  );
} // prettier-ignore

export function About() {
  return (
    <Page>
      <Card className="mx-auto max-w-3xl space-y-6">
        <Heading title="How it works" sub="A 30-minute spoken technical interview that adapts to your answers." />
        <section>
          <h2 className="font-serif text-xl font-semibold text-brand">Levels</h2>
          <ul className="mt-2 space-y-1 text-sm">{LEVELS.map((l) => <li key={l.id}><strong>{l.label}:</strong> {l.description}</li>)}</ul>
        </section>
        <section>
          <h2 className="font-serif text-xl font-semibold text-brand">Going deeper</h2>
          <p className="mt-2 text-sm">Each topic climbs a ladder: what it is, how it works, trade-offs and edge cases, then failure and scale (SDE-2). Strong answers go deeper; when you&apos;re stuck, you get a narrower question.</p>
        </section>
        <section>
          <h2 className="font-serif text-xl font-semibold text-brand">Silence is fine</h2>
          <p className="mt-2 text-sm">Thinking out loud counts as answering. If you&apos;re quiet for a while you&apos;ll hear a gentle nudge, then the question rephrased, then we move on. You can also type instead at any time.</p>
        </section>
        <section>
          <h2 className="font-serif text-xl font-semibold text-brand">Your report</h2>
          <p className="mt-2 text-sm">An overall score, five dimension scores, a topic map, quoted strengths and gaps, and a study plan you can download as a PDF.</p>
        </section>
        <Button onClick={() => navigate("/setup")}>Start a mock interview</Button>
      </Card>
    </Page>
  );
} // prettier-ignore

export function NotFound() {
  return (
    <Page>
      <Card className="mx-auto max-w-md text-center">
        <Heading title="Page not found" sub="That address doesn't exist." />
        <Button onClick={() => navigate("/")}>Go home</Button>
      </Card>
    </Page>
  );
}
