import type { SVGProps } from "react";

/**
 * 内联 stroke 风格图标集。
 *
 * 规范 §6：图标必须用 SVG，禁止 emoji；装饰性图标加 aria-hidden，
 * 独立图标按钮由调用方补 aria-label。不引入额外图标依赖。
 *
 * 统一 24×24 viewBox、1.75 线宽、round 端点，视觉重量与正文一致。
 */
export type IconProps = SVGProps<SVGSVGElement> & {
  /** 语义尺寸：不传则用 className 控制（推荐 Tailwind h-4 w-4） */
  size?: number;
};

const base = (props: IconProps) => {
  const { size, className, ...rest } = props;
  return {
    xmlns: "http://www.w3.org/2000/svg",
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 1.75,
    strokeLinecap: "round" as const,
    strokeLinejoin: "round" as const,
    width: size,
    height: size,
    "aria-hidden": true,
    focusable: false,
    className: className ?? "h-5 w-5",
    ...rest
  };
};

export const MenuIcon = (props: IconProps) => (
  <svg {...base(props)}>
    <path d="M4 7h16M4 12h16M4 17h16" />
  </svg>
);

export const CloseIcon = (props: IconProps) => (
  <svg {...base(props)}>
    <path d="M6 6l12 12M18 6L6 18" />
  </svg>
);

export const SearchIcon = (props: IconProps) => (
  <svg {...base(props)}>
    <circle cx="11" cy="11" r="7" />
    <path d="M20 20l-3.2-3.2" />
  </svg>
);

export const ChevronDownIcon = (props: IconProps) => (
  <svg {...base(props)}>
    <path d="M6 9l6 6 6-6" />
  </svg>
);

export const ChevronRightIcon = (props: IconProps) => (
  <svg {...base(props)}>
    <path d="M9 6l6 6-6 6" />
  </svg>
);

export const ArrowRightIcon = (props: IconProps) => (
  <svg {...base(props)}>
    <path d="M4 12h15" />
    <path d="M13 6l6 6-6 6" />
  </svg>
);

export const PlayIcon = (props: IconProps) => (
  <svg {...base(props)}>
    <path d="M8 5.5v13l11-6.5-11-6.5z" />
  </svg>
);

export const PauseIcon = (props: IconProps) => (
  <svg {...base(props)}>
    <path d="M9 5v14M15 5v14" />
  </svg>
);

export const UploadIcon = (props: IconProps) => (
  <svg {...base(props)}>
    <path d="M12 16V4" />
    <path d="M7 9l5-5 5 5" />
    <path d="M4 15v3a2 2 0 002 2h12a2 2 0 002-2v-3" />
  </svg>
);

export const VideoIcon = (props: IconProps) => (
  <svg {...base(props)}>
    <rect x="3" y="6" width="13" height="12" rx="2" />
    <path d="M16 11l5-3v8l-5-3z" />
  </svg>
);

export const LayersIcon = (props: IconProps) => (
  <svg {...base(props)}>
    <path d="M12 3l9 5-9 5-9-5 9-5z" />
    <path d="M3 13l9 5 9-5" />
  </svg>
);

export const ChatIcon = (props: IconProps) => (
  <svg {...base(props)}>
    <path d="M21 12a8 8 0 01-8 8H8l-5 3 1.5-4.5A8 8 0 0121 12z" />
  </svg>
);

export const BookIcon = (props: IconProps) => (
  <svg {...base(props)}>
    <path d="M4 5.5A2.5 2.5 0 016.5 3H19v15H6.5A2.5 2.5 0 004 20.5v-15z" />
    <path d="M4 20.5V21h15" />
  </svg>
);

export const NoteIcon = (props: IconProps) => (
  <svg {...base(props)}>
    <path d="M5 4h9l5 5v11H5z" />
    <path d="M14 4v5h5" />
    <path d="M8.5 13h7M8.5 16.5h4.5" />
  </svg>
);

export const ClockIcon = (props: IconProps) => (
  <svg {...base(props)}>
    <circle cx="12" cy="12" r="8.5" />
    <path d="M12 7.5V12l3 1.8" />
  </svg>
);

export const UserIcon = (props: IconProps) => (
  <svg {...base(props)}>
    <circle cx="12" cy="8" r="3.5" />
    <path d="M5 20a7 7 0 0114 0" />
  </svg>
);

export const FilterIcon = (props: IconProps) => (
  <svg {...base(props)}>
    <path d="M4 6h16M7 12h10M10 18h4" />
  </svg>
);

export const SortIcon = (props: IconProps) => (
  <svg {...base(props)}>
    <path d="M7 4v16" />
    <path d="M4 17l3 3 3-3" />
    <path d="M14 7h6M14 12h5M14 17h4" />
  </svg>
);

export const GridIcon = (props: IconProps) => (
  <svg {...base(props)}>
    <rect x="4" y="4" width="7" height="7" rx="1.5" />
    <rect x="13" y="4" width="7" height="7" rx="1.5" />
    <rect x="4" y="13" width="7" height="7" rx="1.5" />
    <rect x="13" y="13" width="7" height="7" rx="1.5" />
  </svg>
);

export const AlertIcon = (props: IconProps) => (
  <svg {...base(props)}>
    <path d="M12 4.5l8.5 15h-17l8.5-15z" />
    <path d="M12 10v4" />
    <path d="M12 17h.01" />
  </svg>
);

export const CheckIcon = (props: IconProps) => (
  <svg {...base(props)}>
    <path d="M4.5 12.5l5 5L19.5 7" />
  </svg>
);

export const SendIcon = (props: IconProps) => (
  <svg {...base(props)}>
    <path d="M4.5 12l15-7-6.5 15-2-6-6.5-2z" />
  </svg>
);

export const StopIcon = (props: IconProps) => (
  <svg {...base(props)}>
    <rect x="7" y="7" width="10" height="10" rx="1.5" />
  </svg>
);

export const SparkIcon = (props: IconProps) => (
  <svg {...base(props)}>
    <path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3z" />
  </svg>
);

export const TimelineIcon = (props: IconProps) => (
  <svg {...base(props)}>
    <path d="M6 4v16" />
    <path d="M6 8h4M6 12h7M6 16h5" />
  </svg>
);

export const LogoutIcon = (props: IconProps) => (
  <svg {...base(props)}>
    <path d="M15 5H6a2 2 0 00-2 2v10a2 2 0 002 2h9" />
    <path d="M18 12H9" />
    <path d="M15 8l4 4-4 4" />
  </svg>
);

/** 图示关系：节点 + 连接线，表示「画面里谁指向谁」。 */
export const DiagramIcon = (props: IconProps) => (
  <svg {...base(props)}>
    <rect x="3" y="3" width="6" height="5" rx="1" />
    <rect x="15" y="3" width="6" height="5" rx="1" />
    <rect x="9" y="16" width="6" height="5" rx="1" />
    <path d="M6 8v3h12V8" />
    <path d="M12 11v5" />
  </svg>
);
