import type { ButtonHTMLAttributes, ReactNode } from "react";

type Variant = "primary" | "secondary" | "ghost" | "danger";
type Size = "sm" | "md" | "lg";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: Size;
  loading?: boolean;
  children: ReactNode;
}

// 화면당 primary 는 1개. 나머지는 secondary/ghost (MASTER.md 8장)
const VARIANT: Record<Variant, string> = {
  primary:
    "bg-primary text-on-primary hover:bg-primary-hover disabled:hover:bg-primary",
  secondary:
    "bg-surface text-fg border border-line-strong hover:bg-primary-subtle hover:border-primary",
  ghost: "bg-transparent text-fg-muted hover:bg-unverified-bg hover:text-fg",
  danger: "bg-danger text-white hover:opacity-90",
};

// 터치 타깃 최소 44px — sm 도 h-9 + py 로 실제 히트영역을 벌린다
const SIZE: Record<Size, string> = {
  sm: "h-9 px-3 text-[13px]",
  md: "h-11 px-4 text-sm",
  lg: "h-12 px-6 text-base",
};

export function Button({
  variant = "secondary",
  size = "md",
  loading = false,
  disabled,
  className = "",
  children,
  ...props
}: ButtonProps) {
  return (
    <button
      {...props}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={[
        "inline-flex cursor-pointer items-center justify-center gap-2 rounded-md font-medium",
        "transition-colors duration-200 ease-out",
        "disabled:cursor-not-allowed disabled:opacity-45",
        VARIANT[variant],
        SIZE[size],
        className,
      ].join(" ")}
    >
      {loading && (
        <span
          aria-hidden
          className="size-3.5 animate-spin rounded-full border-2 border-current border-t-transparent"
        />
      )}
      {children}
    </button>
  );
}
