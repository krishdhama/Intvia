/** Thin line icons in the style of the design PNG. Decorative unless given a label. */
import type { ReactNode, SVGProps } from "react";

type Props = SVGProps<SVGSVGElement> & { label?: string };

function Icon({ label, children, ...rest }: Props & { children: ReactNode }) {
  return (
    <svg
      viewBox="0 0 24 24"
      width={20}
      height={20}
      fill="none"
      stroke="currentColor"
      strokeWidth={1.6}
      strokeLinecap="round"
      strokeLinejoin="round"
      role={label ? "img" : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
      {...rest}
    >
      {children}
    </svg>
  );
}

export const MicIcon = (p: Props) => (
  <Icon {...p}>
    <rect x="9" y="3" width="6" height="11" rx="3" />
    <path d="M5 11a7 7 0 0 0 14 0M12 18v3" />
  </Icon>
);
export const LayersIcon = (p: Props) => (
  <Icon {...p}>
    <path d="m12 3 9 5-9 5-9-5 9-5Z" />
    <path d="m3 13 9 5 9-5" />
  </Icon>
);
export const BarsIcon = (p: Props) => (
  <Icon {...p}>
    <path d="M6 20V12M12 20V5M18 20v-9" />
  </Icon>
);
export const UploadIcon = (p: Props) => (
  <Icon {...p}>
    <path d="M12 15V4m0 0-4 4m4-4 4 4M4 15v4a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-4" />
  </Icon>
);
export const ClockIcon = (p: Props) => (
  <Icon {...p}>
    <circle cx="12" cy="12" r="9" />
    <path d="M12 7v5l3 2" />
  </Icon>
);
export const CameraOffIcon = (p: Props) => (
  <Icon {...p}>
    <path d="M3 3l18 18M15 8V7a1 1 0 0 0-1-1H8M4 7v10a1 1 0 0 0 1 1h9a1 1 0 0 0 1-1v-1m0-5 5-3v8" />
  </Icon>
);
export const CameraIcon = (p: Props) => (
  <Icon {...p}>
    <rect x="3" y="6" width="12" height="12" rx="1.5" />
    <path d="m15 11 6-3v8l-6-3" />
  </Icon>
);
export const EndCallIcon = (p: Props) => (
  <Icon {...p}>
    <path d="M3 14c5-5 13-5 18 0l-2.5 2.5-3-2v-2.5a12 12 0 0 0-7 0V14l-3 2L3 14Z" />
  </Icon>
);
export const DownloadIcon = (p: Props) => (
  <Icon {...p}>
    <path d="M12 4v11m0 0-4-4m4 4 4-4M4 19h16" />
  </Icon>
);
export const TargetIcon = (p: Props) => (
  <Icon {...p}>
    <circle cx="12" cy="12" r="9" />
    <circle cx="12" cy="12" r="5" />
    <circle cx="12" cy="12" r="1" />
  </Icon>
);
export const BookIcon = (p: Props) => (
  <Icon {...p}>
    <path d="M3 5h7a2 2 0 0 1 2 2v13a2 2 0 0 0-2-2H3V5Zm18 0h-7a2 2 0 0 0-2 2v13a2 2 0 0 1 2-2h7V5Z" />
  </Icon>
);
export const ChevronIcon = (p: Props) => (
  <Icon {...p}>
    <path d="m9 6 6 6-6 6" />
  </Icon>
);
export const CheckIcon = (p: Props) => (
  <Icon {...p}>
    <path d="m5 12 5 5 9-10" />
  </Icon>
);
export const RepeatIcon = (p: Props) => (
  <Icon {...p}>
    <path d="M4 12a8 8 0 0 1 14-5l2 2m0-5v5h-5M20 12a8 8 0 0 1-14 5l-2-2m0 5v-5h5" />
  </Icon>
);
export const SkipIcon = (p: Props) => (
  <Icon {...p}>
    <path d="m5 5 9 7-9 7V5Zm13 0v14" />
  </Icon>
);
export const KeyboardIcon = (p: Props) => (
  <Icon {...p}>
    <rect x="2" y="6" width="20" height="12" rx="2" />
    <path d="M6 10h.01M10 10h.01M14 10h.01M18 10h.01M7 14h10" />
  </Icon>
);
