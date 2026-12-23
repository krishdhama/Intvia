import { Heading, Page } from "../components/layout";
import { Link } from "../lib/router";
import { LEVELS } from "../setup/validate";
export function Privacy() {
  return (
    <Page>
      <article className="reading">
        <Heading
          title="Your interview data"
          sub="What you share, who processes it, and when it expires."
        />
        <dl>
          <dt>Before you submit</dt>
          <dd>
            The selected résumé file stays in browser memory. The role
            description and level are held in this tab’s session storage. You
            review consent before the setup is submitted.
          </dd>
          <dt>During your interview</dt>
          <dd>
            The API on Render uses Neon for interview state and private storage.
            Cloudflare Workers AI processes interview material for questions,
            feedback and speech. You can type every answer. Recording requires
            microphone permission and submitting sends the recorded clip for
            processing.
          </dd>
          <dt>Your session and report</dt>
          <dd>
            Your browser keeps the session identifier so you can return. Treat
            the session link as private. The report and transcript expire after
            24 hours. Use “Delete my data now” in the report to delete the
            session earlier.
          </dd>
          <dt>Daily limits</dt>
          <dd>
            The service counts starts using a daily salted hash of the network
            address. A shared daily usage counter also helps keep interviews
            within the available AI budget.
          </dd>
        </dl>
      </article>
    </Page>
  );
}
export function About() {
  return (
    <Page>
      <article className="reading">
        <Heading
          title="How Intvia interviews"
          sub="One software interview, built around the role and the work you bring."
        />
        <h2>Choose your level</h2>
        <dl>
          {LEVELS.map((l) => (
            <div key={l.id}>
              <dt>{l.label}</dt>
              <dd>{l.description}</dd>
            </div>
          ))}
        </dl>
        <h2>Follow the question</h2>
        <p>
          Project experience and the job description guide preparation. The
          interviewer can probe a detail, simplify a question, or move to
          another topic. Type an answer or record and submit one.
        </p>
        <h2>Review the evidence</h2>
        <p>
          Read the assessment alongside your actual answers. The report includes
          strengths, improvement opportunities and practice priorities, and you
          can print or save it as a PDF.
        </p>
        <Link className="action" href="/setup">
          Start your interview ↗
        </Link>
      </article>
    </Page>
  );
}
export function NotFound() {
  return (
    <Page>
      <article className="reading">
        <p className="eyebrow">404</p>
        <Heading
          title="Page not found"
          sub="This address doesn’t match an Intvia page."
        />
        <div className="actions">
          <Link href="/" className="action">
            Go home
          </Link>
          <Link href="/setup" className="text-action">
            Interview setup →
          </Link>
        </div>
      </article>
    </Page>
  );
}
