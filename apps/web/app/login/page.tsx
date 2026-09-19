"use client";

import { Suspense, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  ArrowRightIcon,
  ChartLineUpIcon,
  EyeIcon,
  EyeSlashIcon,
  FileTextIcon,
  SealCheckIcon,
} from "@phosphor-icons/react/dist/ssr";
import { Button } from "@/components/ui/Button";
import { useSession } from "@/lib/sessionContext";
import { ApiError } from "@/lib/fetchJson";
import type { LoginRequest, Session } from "@/types/auth";

/**
 * S0 로그인 — 회사코드 + 아이디 + 비밀번호 (TTJ068).
 *
 * **회원가입 링크를 두지 않는다.** 계정은 항상 회사 관리자가 발급한다.
 * 가입 경로가 없으면 외부인 유입 경로도 없다 (requirements.md 5.3).
 *
 * 로그인 실패 시 무엇이 틀렸는지 구분해 알려주지 않는다 — 회사코드나 아이디가
 * 실재하는지를 알려주는 셈이 되기 때문이다 (functional-spec.md F-A1).
 *
 * **[체험 계정] 버튼은 없다.** 백엔드가 붙으면서 그 버튼은 비밀번호를 프론트 번들에
 * 박아야 동작하는데, 그 값은 누구나 꺼내볼 수 있다. 심사 시연용 계정은
 * 서버 시드로 만들고 자격증명은 PT 자료로 전달한다 (requirements.md 5.4).
 */
const ORG_CODE_KEY = "tj:org-code";

export default function LoginPage() {
  return (
    <Suspense fallback={null}>
      <LoginView />
    </Suspense>
  );
}

function LoginView() {
  const router = useRouter();
  const params = useSearchParams();
  const { signIn } = useSession();

  // 오픈 리다이렉트 방지 — 내부 경로만 허용한다
  const raw = params.get("next") ?? "/home";
  const next = raw.startsWith("/") && !raw.startsWith("//") ? raw : "/home";

  const [orgCode, setOrgCode] = useState(() => {
    if (typeof window === "undefined") return "";
    return localStorage.getItem(ORG_CODE_KEY) ?? "";
  });
  const [remember, setRemember] = useState(true);
  const [loginId, setLoginId] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const canSubmit =
    orgCode.trim() !== "" && loginId.trim() !== "" && password !== "";

  async function submit(credentials: LoginRequest) {
    setBusy(true);
    setError(null);
    try {
      const session = await signIn(credentials);
      afterLogin(session);
    } catch (e) {
      // 로그인 실패 사유는 서버도 구분해 주지 않는다 (F-A1).
      // 다만 서버가 죽어 있는 경우는 사용자가 고칠 수 없는 문제라 따로 알린다
      const offline = e instanceof TypeError;
      setError(
        offline
          ? "서버에 연결하지 못했습니다. API 서버가 실행 중인지 확인해 주세요."
          : e instanceof ApiError ? e.message : "로그인하지 못했습니다. 다시 시도해 주세요.",
      );
      setPassword("");
      setBusy(false);
    }
  }

  function afterLogin(session: Session) {
    if (remember) {
      localStorage.setItem(ORG_CODE_KEY, session.org.code);
    } else {
      localStorage.removeItem(ORG_CODE_KEY);
    }
    // 로그인 직후 화면이 그 회사 관할 지역을 가리키는 건 RegionProvider가
    // session.org를 보고 스스로 맞춘다(TTJ002) — 새로고침 후에도 같은 로직이
    // 적용돼야 해서 로그인 액션에만 있던 처리를 거기로 옮겼다.
    router.replace(session.user.mustChangePassword ? "/password" : next);
  }

  return (
    <div className="mx-auto grid min-h-[calc(100dvh-3.5rem)] max-w-[1100px] items-center gap-10 px-4 py-10 md:grid-cols-[1fr_minmax(380px,420px)] md:px-6 md:py-14">
      <Intro />

      <section className="rounded-xl border border-line bg-surface p-6 shadow-sm md:p-7">
        <h2 className="text-xl font-bold tracking-tight text-fg">로그인</h2>
        <p className="mt-1.5 text-sm leading-relaxed text-fg-muted">
          기관에서 발급받은 계정으로 들어옵니다.
        </p>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (!canSubmit || busy) return;
            void submit({ orgCode, loginId, password });
          }}
          className="mt-6 flex flex-col gap-4"
        >
          {/*
            빈 칸에 예시값을 회색으로 넣지 않는다. 사용자가 "이미 채워져 있나?" 로
            읽는다. 각 칸 위에 라벨이 있으므로 칸 안에 "아이디" 라고 또 쓰는 것도
            같은 말의 반복이다. 설명이 필요한 것만 칸 아래 도움말로 내린다.
          */}
          <Field
            id="orgCode"
            label="회사코드"
            value={orgCode}
            onChange={setOrgCode}
            autoComplete="organization"
            hint="기관에서 발급받은 코드입니다. 대소문자는 구분하지 않습니다."
            // 무엇을 입력하는 칸인지 형태로 보여준다
            className="uppercase tracking-wide"
          />
          <Field
            id="loginId"
            label="아이디"
            value={loginId}
            onChange={setLoginId}
            autoComplete="username"
          />
          <Field
            id="password"
            label="비밀번호"
            type="password"
            value={password}
            onChange={setPassword}
            autoComplete="current-password"
          />

          <label className="flex w-fit cursor-pointer items-center gap-2 text-sm text-fg-muted">
            <input
              type="checkbox"
              checked={remember}
              onChange={(e) => setRemember(e.target.checked)}
              className="size-4 accent-[var(--tj-color-primary)]"
            />
            회사코드 기억하기
          </label>

          {error && (
            <p
              role="alert"
              className="rounded-md bg-danger-bg px-3 py-2.5 text-sm leading-relaxed text-danger"
            >
              {error}
            </p>
          )}

          <Button
            type="submit"
            variant="primary"
            size="lg"
            loading={busy}
            disabled={!canSubmit}
          >
            로그인
            <ArrowRightIcon size={17} weight="bold" aria-hidden />
          </Button>
        </form>

        <p className="mt-6 rounded-md bg-unverified-bg px-3 py-2.5 text-xs leading-relaxed text-unverified">
          계정은 소속 기관의 관리자가 발급합니다. 비밀번호를 잊었다면 기관
          관리자에게 초기화를 요청하세요.
        </p>
      </section>
    </div>
  );
}

function Field({
  id,
  label,
  value,
  onChange,
  type = "text",
  autoComplete,
  hint,
  className = "",
}: {
  id: string;
  label: string;
  value: string;
  onChange: (v: string) => void;
  type?: string;
  autoComplete?: string;
  hint?: string;
  className?: string;
}) {
  const hintId = hint ? `${id}-hint` : undefined;
  const [shown, setShown] = useState(false);
  const isPassword = type === "password";

  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-sm font-semibold text-fg">
        {label}
      </label>
      <div className="relative flex flex-col">
        <input
          id={id}
          type={isPassword && shown ? "text" : type}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          autoComplete={autoComplete}
          aria-describedby={hintId}
          className={`h-11 rounded-md border border-line-strong bg-surface px-3 text-md text-fg focus:border-primary focus:outline focus:outline-2 focus:outline-offset-1 focus:outline-primary ${isPassword ? "pr-12" : ""} ${className}`}
        />
        {isPassword && (
          <button
            type="button"
            onClick={() => setShown((v) => !v)}
            aria-label={shown ? "비밀번호 숨기기" : "비밀번호 표시"}
            aria-pressed={shown}
            className="absolute right-1 top-1/2 inline-flex size-11 -translate-y-1/2 cursor-pointer items-center justify-center rounded-md text-fg-muted hover:text-fg"
          >
            {shown ? <EyeSlashIcon size={18} aria-hidden /> : <EyeIcon size={18} aria-hidden />}
          </button>
        )}
      </div>
      {hint && (
        <p id={hintId} className="text-xs leading-relaxed text-fg-subtle">
          {hint}
        </p>
      )}
    </div>
  );
}

function Intro() {
  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-3">
        <h1 className="text-2xl font-bold leading-tight tracking-tight text-fg md:text-3xl">
          어디가 뜰지,
          <br />
          데이터가 먼저 알려줍니다.
        </h1>
        <p className="max-w-[44ch] text-md leading-relaxed text-fg-muted">
          공공 관광데이터로 기회를 찾고, 근거가 붙은 기획안과 보고 문서까지 한
          번에 만듭니다.
        </p>
      </div>

      <ul className="flex flex-col gap-3">
        <Point Icon={ChartLineUpIcon} title="지역 지표·기회 감지">
          방문자 추이, 수요 강도, 집중 위험도로 유망 지역과 테마를 먼저 찾습니다.
        </Point>
        <Point Icon={SealCheckIcon} title="모든 장소에 출처">
          공공API 근거가 없는 장소는 결과에 넣지 않습니다.
        </Point>
        <Point Icon={FileTextIcon} title="소속에 맞는 문서">
          지자체는 보고서, 여행사는 운영 기획서와 홍보 카피로 나옵니다.
        </Point>
      </ul>

      <Link
        href="/"
        className="w-fit text-sm font-medium text-fg-muted underline-offset-4 hover:text-primary hover:underline"
      >
        서비스 소개 다시 보기
      </Link>
    </div>
  );
}

function Point({
  Icon,
  title,
  children,
}: {
  Icon: React.ComponentType<{
    size?: number;
    weight?: "fill";
    className?: string;
  }>;
  title: string;
  children: React.ReactNode;
}) {
  return (
    <li className="flex gap-3">
      <span className="mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-md bg-primary-subtle">
        <Icon size={17} weight="fill" className="text-primary" />
      </span>
      <span className="flex flex-col gap-0.5">
        <span className="text-sm font-semibold text-fg">{title}</span>
        <span className="text-sm leading-relaxed text-fg-muted">{children}</span>
      </span>
    </li>
  );
}
