import Link from "next/link";
import { ArrowLeftIcon } from "@phosphor-icons/react/dist/ssr";

/** 아직 안 만든 화면의 틀. 흐름을 클릭으로 따라갈 수 있게만 해둔다 */
export function PagePlaceholder({
  screen,
  title,
  purpose,
  blocks,
  back = "/dashboard",
}: {
  screen: string;
  title: string;
  purpose: string;
  blocks: string[];
  back?: string;
}) {
  return (
    <div className="mx-auto flex max-w-[900px] flex-col gap-5 px-4 py-8 md:px-6">
      <Link
        href={back}
        className="inline-flex h-9 w-fit items-center gap-1 rounded-md px-2 text-sm text-fg-muted hover:bg-unverified-bg hover:text-fg"
      >
        <ArrowLeftIcon size={16} aria-hidden />
        뒤로
      </Link>

      <div className="flex flex-col gap-2">
        <span className="w-fit rounded-full bg-primary-subtle px-2.5 py-1 text-xs font-semibold text-primary">
          {screen}
        </span>
        <h1 className="text-xl font-bold tracking-tight text-fg">{title}</h1>
        <p className="text-sm text-fg-muted">{purpose}</p>
      </div>

      <ul className="flex flex-col gap-2">
        {blocks.map((b) => (
          <li
            key={b}
            className="rounded-lg border border-dashed border-line-strong bg-surface px-4 py-5 text-sm text-fg-subtle"
          >
            {b}
          </li>
        ))}
      </ul>
    </div>
  );
}
