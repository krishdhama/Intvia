/** `/dev/gallery`: every shared component and token in one place (development only). */
import { CameraIcon, EndCallIcon, MicIcon } from "../components/icons";
import { Heading, Page, Stepper } from "../components/layout";
import {
  Button,
  Card,
  Notice,
  Pill,
  RoundButton,
  ScoreBar,
  Spinner,
  Waveform,
} from "../components/ui";
import { JdTextarea, LevelPicker, ResumeDropzone } from "../setup/fields";
import { tokens } from "../styles/tokens";

export default function Gallery() {
  return (
    <Page>
      <Heading title="Component gallery" sub="Tokens and shared components from docs/ui/design-system.png." />
      <div className="grid grid-cols-2 gap-6">
        <Card title="Colour tokens">
          <ul className="grid grid-cols-2 gap-2 text-xs">
            {Object.entries(tokens).map(([name, hex]) => (
              <li key={name} className="flex items-center gap-2">
                <span className="h-6 w-6 rounded border border-line" style={{ background: hex }} /> {name} {hex}
              </li>
            ))}
          </ul>
        </Card>
        <Card title="Buttons and notices">
          <div className="flex flex-wrap gap-3">
            <Button>Primary</Button><Button variant="secondary">Secondary</Button>
            <Button variant="danger">Danger</Button><Button disabled>Disabled</Button>
          </div>
          <div className="mt-4 space-y-2">
            <Notice>Info notice</Notice><Notice tone="warn">Warning notice</Notice>
            <Notice tone="danger">Error notice</Notice><Notice tone="success">Success notice</Notice>
          </div>
        </Card>
        <Card title="Interview room">
          <Waveform active />
          <div className="mt-3 flex justify-center"><Pill><MicIcon /> <strong>Listening…</strong> We can hear you.</Pill></div>
          <div className="mt-4 flex justify-center gap-8">
            <RoundButton icon={<MicIcon />} label="Mic on" tone="success" />
            <RoundButton icon={<CameraIcon />} label="Camera on" />
            <RoundButton icon={<EndCallIcon />} label="End interview" tone="danger" />
          </div>
          <div className="mt-4"><Spinner label="Thinking…" /></div>
        </Card>
        <Card title="Scores and stepper">
          <ScoreBar label="Depth" value={3.4} max={5} /><ScoreBar label="Overall" value={72} max={100} />
          <div className="mt-4"><Stepper current="Interview" /></div>
        </Card>
        <Card title="Setup fields" className="col-span-2 space-y-4">
          <ResumeDropzone file={null} onFile={() => {}} />
          <JdTextarea value="" onChange={() => {}} />
          <LevelPicker value="sde1" onChange={() => {}} />
        </Card>
      </div>
    </Page>
  );
} // prettier-ignore
