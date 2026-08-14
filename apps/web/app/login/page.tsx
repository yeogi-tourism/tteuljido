"use client";

import { Suspense, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  ArrowRightIcon,
  ChartLineUpIcon,
  FileTextIcon,
  PlayCircleIcon,
  SealCheckIcon,
} from "@phosphor-icons/react/dist/ssr";
import { Button } from "@/components/ui/Button";
import { useRegion } from "@/lib/regionContext";
import { useSession } from "@/lib/sessionContext";
import { DEMO_LOGINS } from "@/lib/mocks/auth";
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
 * 체험 계정 버튼은 값 통과가 아니라 **미리 만들어 둔 진짜 계정으로 로그인**한다.
 * 심사 시연 중 타이핑을 0회로 만드는 것이 목적이다.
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
  const { setRegion } = useRegion();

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

  async function submit(credentials: LoginRequest, isDemo = false) {
    setBusy(true);
    setError(null);
    try {
      const session = await signIn(credentials);
      afterLogin(session, isDemo);
    } catch {
      // 사유를 구분하지 않는다 (F-A1)
      setError("회사코드, 아이디 또는 비밀번호가 올바르지 않습니다.");
      setPassword("");
      setBusy(false);
    }
  }

  function afterLogin(session: Session, isDemo: boolean) {
    if (remember && !isDemo) {
      localStorage.setItem(ORG_CODE_KEY, session.org.code);
    }
    // 로그인 직후 화면이 바로 그 회사 관할 지역을 가리키게 한다 (TTJ002)
    setRegion(session.org.areaCode, session.org.sigunguCode);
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
          <Field
            id="orgCode"
            label="회사코드"
            placeholder="GOKSEONG"
            value={orgCode}
            onChange={setOrgCode}
            autoComplete="organization"
            // 대소문자를 구분하지 않는다는 것을 입력 단계에서 보여준다
            className="uppercase tracking-wide"
          />
          <Field
            id="loginId"
            label="아이디"
            placeholder="kim"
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

        <div className="mt-6 border-t border-line pt-5">
          <p className="text-xs font-semibold text-fg-muted">
            체험 계정으로 둘러보기
          </p>
          <div className="mt-2.5 flex flex-col gap-2">
            {DEMO_LOGINS.map((d) => (
              <button
                key={d.key}
                type="button"
                disabled={busy}
                onClick={() => void submit(d.credentials, true)}
                className="inline-flex h-11 cursor-pointer items-center gap-2 rounded-md border border-line-strong bg-surface px-3 text-sm font-medium text-fg transition-colors duration-200 ease-out hover:border-primary hover:bg-primary-subtle disabled:cursor-not-allowed disabled:opacity-45"
              >
                <PlayCircleIcon
                  size={17}
                  weight="fill"
                  aria-hidden
                  className="text-primary"
                />
                {d.label}
              </button>
            ))}
          </div>
        </div>

        <p className="mt-5 rounded-md bg-unverified-bg px-3 py-2.5 text-xs leading-relaxed text-unverified">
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
  placeholder,
  value,
  onChange,
  type = "text",
  autoComplete,
  className = "",
}: {
  id: string;
  label: string;
  placeholder?: string;
  value: string;
  onChange: (v: string) => void;
  type?: string;
  autoComplete?: string;
  className?: string;
}) {
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-sm font-semibold text-fg">
        {label}
      </label>
      <input
        id={id}
        type={type}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        autoComplete={autoComplete}
        className={`h-11 rounded-md border border-line-strong bg-surface px-3 text-md text-fg placeholder:text-fg-subtle placeholder:normal-case focus:border-primary focus:outline focus:outline-2 focus:outline-offset-1 focus:outline-primary ${className}`}
      />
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
          방문자 추이, 수요 강도, 30일 집중률로 유망 지역과 테마를 먼저 찾습니다.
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
