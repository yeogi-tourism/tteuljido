"use client";

import { useCallback, useState } from "react";
import {
  CopyIcon,
  KeyIcon,
  PlusIcon,
  ProhibitIcon,
  ArrowCounterClockwiseIcon,
} from "@phosphor-icons/react/dist/ssr";
import { Button } from "@/components/ui/Button";
import {
  createMember,
  getMembers,
  resetMemberPassword,
  updateMember,
} from "@/lib/api/auth";
import { useAsync } from "@/lib/useAsync";
import { useSession } from "@/lib/sessionContext";
import type { Member, Role } from "@/types/auth";
import { formatDate } from "@/lib/format";

/**
 * S8 조직 관리 — 관리자 전용 (TTJ069).
 *
 * **별도 사이트로 빼지 않는다.** 관리자도 평소엔 기획을 만드는 실무자라
 * 사이트가 갈리면 로그인을 두 번 하게 된다 (frontend-progress.md 08-14 결정).
 *
 * 접근 통제 3겹 중 여기는 2겹째(화면 가드)다. 사이드바 메뉴 숨김이 1겹,
 * 서버 403 이 3겹이고 **실제 방어는 3겹째뿐이다** (screen-design.md S8).
 *
 * 임시 비밀번호는 생성 응답에서 한 번만 나온다. 다시 조회할 수 없으므로
 * 화면을 벗어나기 전에 관리자가 옮겨 적어야 한다 (functional-spec.md F-A3).
 */
export default function OrgPage() {
  const { ready, session, isAdmin } = useSession();

  if (!ready || !session) return null;

  // 화면 가드. 서버가 403 으로 거부하는 것과 별개의 편의 장치다
  if (!isAdmin) {
    return (
      <div className="mx-auto flex max-w-[520px] flex-col items-center gap-3 px-4 py-20 text-center">
        <ProhibitIcon size={36} weight="fill" aria-hidden className="text-fg-subtle" />
        <h1 className="text-lg font-bold text-fg">권한이 없습니다</h1>
        <p className="text-sm leading-relaxed text-fg-muted">
          조직 관리는 기관 관리자만 사용할 수 있습니다.
        </p>
      </div>
    );
  }

  return <MemberList />;
}

function MemberList() {
  const { session, user } = useSession();
  const load = useCallback(() => getMembers(), []);
  const { status, data, error, retry } = useAsync(load);

  const [adding, setAdding] = useState(false);
  const [issued, setIssued] = useState<{ name: string; password: string } | null>(
    null,
  );

  return (
    <div className="mx-auto flex max-w-[1000px] flex-col gap-5 px-4 py-6 md:px-6 md:py-8">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div className="flex flex-col gap-1">
          <h1 className="text-xl font-bold tracking-tight text-fg">조직 관리</h1>
          <p className="text-sm text-fg-muted">
            {session?.org.name}
            <span className="ml-2 rounded bg-unverified-bg px-1.5 py-0.5 font-mono text-xs text-fg-muted">
              {session?.org.code}
            </span>
          </p>
        </div>
        <Button variant="primary" onClick={() => setAdding(true)}>
          <PlusIcon size={16} weight="bold" aria-hidden />
          직원 추가
        </Button>
      </header>

      {issued && (
        <TemporaryPasswordNotice
          name={issued.name}
          password={issued.password}
          onClose={() => setIssued(null)}
        />
      )}

      {adding && (
        <AddMemberForm
          onCancel={() => setAdding(false)}
          onCreated={(name, password) => {
            setAdding(false);
            setIssued({ name, password });
            retry();
          }}
        />
      )}

      {status === "loading" && (
        <div className="h-40 animate-pulse rounded-lg bg-unverified-bg" />
      )}

      {status === "error" && (
        <div className="flex flex-col items-start gap-3 rounded-lg border border-line bg-surface p-5">
          <p className="text-sm text-fg-muted">{error}</p>
          <Button size="sm" onClick={retry}>
            다시 시도
          </Button>
        </div>
      )}

      {status === "ready" && (
        <div className="overflow-x-auto rounded-lg border border-line bg-surface">
          <table className="w-full min-w-[720px] border-collapse text-sm">
            <thead>
              <tr className="border-b border-line text-left text-xs text-fg-subtle">
                <Th>이름</Th>
                <Th>부서</Th>
                <Th>직함</Th>
                <Th>로그인 ID</Th>
                <Th>최근 접속</Th>
                <Th>권한</Th>
                <Th>상태</Th>
                <Th> </Th>
              </tr>
            </thead>
            <tbody>
              {data.members.map((m) => (
                <MemberRow
                  key={m.id}
                  member={m}
                  isSelf={m.id === user?.id}
                  onChanged={retry}
                  onIssued={(password) => setIssued({ name: m.name, password })}
                />
              ))}
            </tbody>
          </table>
        </div>
      )}

      <p className="rounded-md bg-unverified-bg px-3 py-2.5 text-xs leading-relaxed text-unverified">
        비밀번호는 복원할 수 없는 형태로 저장됩니다. 직원이 비밀번호를 잊으면
        <strong className="font-semibold"> 초기화</strong>로 임시 비밀번호를 새로
        발급하세요.
      </p>
    </div>
  );
}

function MemberRow({
  member,
  isSelf,
  onChanged,
  onIssued,
}: {
  member: Member;
  isSelf: boolean;
  onChanged: () => void;
  onIssued: (password: string) => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const suspended = member.status === "suspended";

  async function run(fn: () => Promise<unknown>) {
    setBusy(true);
    setError(null);
    try {
      await fn();
      onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "계정을 변경하지 못했습니다. 다시 시도해 주세요.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <tr className={`border-b border-line last:border-0 ${suspended ? "opacity-55" : ""}`}>
      <Td>
        <span className="font-medium text-fg">{member.name}</span>
        {isSelf && <span className="ml-1.5 text-xs text-fg-subtle">(나)</span>}
      </Td>
      <Td>{member.department}</Td>
      <Td>{member.title}</Td>
      <Td>
        <span className="font-mono text-xs">{member.loginId}</span>
      </Td>
      <Td>
        {member.lastLoginAt
          ? formatDate(member.lastLoginAt)
          : "—"}
      </Td>
      <Td>
        <span
          className={
            member.role === "admin"
              ? "rounded bg-primary-subtle px-1.5 py-0.5 text-xs font-medium text-primary"
              : "text-xs text-fg-muted"
          }
        >
          {member.role === "admin" ? "관리자 (admin)" : "일반 (member)"}
        </span>
      </Td>
      <Td>
        <span className={`text-xs ${suspended ? "text-danger" : "text-fg-muted"}`}>
          {suspended ? "중지됨" : "사용 중"}
        </span>
        {member.mustChangePassword && (
          <span className="mt-1 block text-xs text-warning-text">첫 로그인 시 비밀번호 변경 필요</span>
        )}
      </Td>
      <Td className="sticky right-0 bg-surface">
        <span className="flex justify-end gap-1">
          <IconButton
            label="비밀번호 초기화"
            disabled={busy || suspended || isSelf}
            onClick={() =>
              run(async () => {
                const { temporaryPassword } = await resetMemberPassword(member.id);
                onIssued(temporaryPassword);
              })
            }
          >
            <KeyIcon size={15} aria-hidden />
          </IconButton>

          {/* 관리자가 자기 자신을 내리거나 중지하면 회사에 관리자가 0명이 될 수 있다 */}
          <IconButton
            label={member.role === "admin" ? "일반으로 변경" : "관리자로 변경"}
            disabled={busy || isSelf || suspended}
            onClick={() =>
              run(() =>
                updateMember(member.id, {
                  role: (member.role === "admin" ? "member" : "admin") as Role,
                }),
              )
            }
          >
            <span className="text-[11px] font-semibold">
              {member.role === "admin" ? "일반" : "관리"}
            </span>
          </IconButton>

          <IconButton
            label={suspended ? "다시 사용" : "사용 중지"}
            disabled={busy || isSelf}
            onClick={() =>
              run(() =>
                updateMember(member.id, {
                  status: suspended ? "active" : "suspended",
                }),
              )
            }
          >
            {suspended ? (
              <ArrowCounterClockwiseIcon size={15} aria-hidden />
            ) : (
              <ProhibitIcon size={15} aria-hidden />
            )}
          </IconButton>
        </span>
        {error && <p role="alert" className="mt-2 max-w-64 text-xs text-danger">{error}</p>}
      </Td>
    </tr>
  );
}

function AddMemberForm({
  onCancel,
  onCreated,
}: {
  onCancel: () => void;
  onCreated: (name: string, password: string) => void;
}) {
  const [form, setForm] = useState({
    name: "",
    department: "",
    title: "",
    loginId: "",
    role: "member" as Role,
  });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const canSubmit =
    form.name.trim() !== "" && /^[A-Za-z0-9._-]{1,64}$/.test(form.loginId.trim());

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!canSubmit || busy) return;
    setBusy(true);
    setError(null);
    try {
      const res = await createMember({ ...form, loginId: form.loginId.trim(), name: form.name.trim() });
      onCreated(res.member.name, res.temporaryPassword);
    } catch (err) {
      setError(err instanceof Error ? err.message : "추가하지 못했습니다.");
      setBusy(false);
    }
  }

  return (
    <form
      onSubmit={submit}
      className="flex flex-col gap-4 rounded-lg border border-primary bg-primary-subtle/40 p-5"
    >
      <h2 className="text-sm font-bold text-fg">직원 추가</h2>

      {/* 빈 칸에 예시값을 회색으로 넣지 않는다 — 채워져 있는 것으로 읽힌다.
          설명이 필요한 칸만 아래 도움말로 내린다 */}
      <div className="grid gap-3 sm:grid-cols-2">
        <Input
          id="name"
          label="이름"
          value={form.name}
          onChange={(v) => setForm({ ...form, name: v })}
        />
        <Input
          id="loginId"
          label="로그인 ID"
          value={form.loginId}
          onChange={(v) => setForm({ ...form, loginId: v })}
          hint="영문·숫자·점·밑줄·하이픈, 최대 64자. 회사 안에서만 겹치지 않으면 됩니다."
        />
        <Input
          id="department"
          label="부서 (선택)"
          value={form.department}
          onChange={(v) => setForm({ ...form, department: v })}
        />
        <Input
          id="title"
          label="직함"
          value={form.title}
          onChange={(v) => setForm({ ...form, title: v })}
          hint="문서 발신 명의에 쓰입니다. 예) 과장, 주무관"
        />
      </div>

      <fieldset className="flex flex-col gap-2">
        <legend className="mb-1.5 text-sm font-semibold text-fg">권한</legend>
        <div className="flex gap-2">
          {(
            [
              { value: "member", label: "일반", desc: "기획 생성·편집" },
              { value: "admin", label: "관리자", desc: "직원 계정 관리 추가" },
            ] as const
          ).map((o) => (
            <label
              key={o.value}
              className={`flex flex-1 cursor-pointer flex-col gap-0.5 rounded-lg border p-3 transition-colors duration-200 ease-out ${
                form.role === o.value
                  ? "border-primary bg-surface"
                  : "border-line-strong bg-surface hover:border-primary"
              }`}
            >
              <input
                type="radio"
                name="role"
                checked={form.role === o.value}
                onChange={() => setForm({ ...form, role: o.value })}
                className="sr-only"
              />
              <span
                className={`text-sm font-semibold ${form.role === o.value ? "text-primary" : "text-fg"}`}
              >
                {o.label}
              </span>
              <span className="text-xs text-fg-subtle">{o.desc}</span>
            </label>
          ))}
        </div>
      </fieldset>

      {error && (
        <p
          role="alert"
          className="rounded-md bg-danger-bg px-3 py-2.5 text-sm text-danger"
        >
          {error}
        </p>
      )}

      <div className="flex justify-end gap-2">
        <Button type="button" variant="ghost" onClick={onCancel}>
          취소
        </Button>
        <Button type="submit" variant="primary" loading={busy} disabled={!canSubmit}>
          추가
        </Button>
      </div>
    </form>
  );
}

/** 임시 비밀번호는 여기서만 볼 수 있다 — 닫으면 끝이다 (F-A3) */
function TemporaryPasswordNotice({
  name,
  password,
  onClose,
}: {
  name: string;
  password: string;
  onClose: () => void;
}) {
  const [copied, setCopied] = useState(false);
  const [copyError, setCopyError] = useState(false);

  return (
    <div className="flex flex-col gap-3 rounded-lg border border-evidence bg-evidence-bg p-5">
      <p className="text-sm font-semibold text-fg">
        {name} 계정의 임시 비밀번호가 발급되었습니다
      </p>

      <div className="flex flex-wrap items-center gap-3">
        <code className="rounded-md border border-line-strong bg-surface px-3 py-2 font-mono text-lg font-bold tracking-wider text-fg">
          {password}
        </code>
        <Button
          size="sm"
          onClick={async () => {
            setCopyError(false);
            try {
              await navigator.clipboard.writeText(password);
              setCopied(true);
            } catch {
              setCopyError(true);
            }
          }}
        >
          <CopyIcon size={15} aria-hidden />
          {copied ? "복사됨" : "복사"}
        </Button>
      </div>

      {copyError && <p role="alert" className="text-xs text-danger">복사하지 못했습니다. 위 임시 비밀번호를 직접 선택해 복사해 주세요.</p>}

      <p className="text-xs leading-relaxed text-fg-muted">
        <strong className="font-semibold text-danger">
          지금 복사해서 본인에게 전달하세요.
        </strong>{" "}
        서버에는 암호화된 형태로만 저장되어 이후에는 다시 확인할 수 없습니다.
        본인은 첫 로그인 때 비밀번호를 변경하게 됩니다.
      </p>

      <button
        type="button"
        onClick={onClose}
        className="w-fit cursor-pointer text-xs font-medium text-fg-muted underline-offset-4 hover:text-fg hover:underline"
      >
        전달했습니다 · 닫기
      </button>
    </div>
  );
}

/* ------------------------------------------------------------------ */

function Th({ children }: { children: React.ReactNode }) {
  return <th className="px-3 py-2.5 font-medium">{children}</th>;
}

function Td({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return <td className={`px-3 py-3 text-fg-muted ${className}`}>{children}</td>;
}

function IconButton({
  label,
  disabled,
  onClick,
  children,
}: {
  label: string;
  disabled?: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      title={label}
      aria-label={label}
      disabled={disabled}
      onClick={onClick}
      className="inline-flex size-8 cursor-pointer items-center justify-center rounded-md border border-line-strong bg-surface text-fg-muted transition-colors duration-200 ease-out hover:border-primary hover:text-primary disabled:cursor-not-allowed disabled:opacity-35 disabled:hover:border-line-strong disabled:hover:text-fg-muted"
    >
      {children}
    </button>
  );
}

function Input({
  id,
  label,
  value,
  onChange,
  hint,
}: {
  id: string;
  label: string;
  value: string;
  onChange: (v: string) => void;
  hint?: string;
}) {
  const hintId = hint ? `${id}-hint` : undefined;

  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-sm font-semibold text-fg">
        {label}
      </label>
      <input
        id={id}
        value={value}
        maxLength={id === "loginId" ? 64 : id === "title" ? 30 : 50}
        onChange={(e) => onChange(e.target.value)}
        autoComplete="off"
        aria-describedby={hintId}
        className="h-11 rounded-md border border-line-strong bg-surface px-3 text-md text-fg focus:border-primary focus:outline focus:outline-2 focus:outline-offset-1 focus:outline-primary"
      />
      {hint && (
        <p id={hintId} className="text-xs leading-relaxed text-fg-subtle">
          {hint}
        </p>
      )}
    </div>
  );
}
