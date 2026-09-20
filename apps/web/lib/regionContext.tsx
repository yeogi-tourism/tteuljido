"use client";

import {
  Suspense,
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { useSearchParams } from "next/navigation";
import { getRegions } from "@/lib/api/regions";
import { ApiError } from "@/lib/fetchJson";
import { useSession } from "@/lib/sessionContext";
import { areaCodeOf, type Region } from "@/types/regions";

/**
 * 지역 선택값을 전 화면이 공유한다 (TTJ002).
 * 지역이 필요한 화면(대시보드, 기획 만들기)이 각자 자체 선택기로 이 값을
 * 바꾼다 — 바꾸면 트렌드 레이더 지표가 같은 지역으로 갱신된다 (TTJ017 완료 조건).
 *
 * 선택값은 **법정동 시군구 5자리 하나**다. 예전에는 `(areaCode, sigunguCode)` 두 값이었는데,
 * 법정동은 앞 2자리가 곧 시도라 쪼갤 이유가 없다 (`docs/spec/external-api-spec.md` 5장).
 *
 * 세션 유지는 sessionStorage — **조직 코드별로 키를 나눈다**(`tj:region:{orgCode}`).
 * 한 브라우저 탭에서 계정을 바꿔 가며 쓰면(데모·QA에서 흔함) 공용 키 하나로는
 * 다른 조직이 저장해 둔 값이 그대로 새어 들어온다 — 곡성 계정으로 들어가도
 * 직전에 테스트한 춘천 값이 복원되던 원인이었다. 조직마다 처음 들어오면 그
 * 조직의 관할 지역(`org.ldongCode`)을 기본값으로 삼고, 그다음부터는 그 조직
 * 안에서 마지막으로 고른 값을 기억한다.
 */
const STORAGE_KEY = "tj:region";
const DEFAULT_LDONG = "30200"; // 대전광역시 유성구 — 조직 정보를 아직 모를 때만 쓰는 임시값. 기회 카드가 있는 지역으로 둔다

function storageKey(orgCode: string | null): string {
  return orgCode ? `${STORAGE_KEY}:${orgCode}` : STORAGE_KEY;
}

interface RegionState {
  /** 법정동 시군구 5자리 */
  ldongCode: string;
  regions: Region[];
  label: string;
  setRegion: (ldongCode: string) => void;
  /** 지도에서 시도만 넘어온 경우 — 해당 시도의 첫 기초지자체로 맞춘다 */
  setArea: (areaCode: string) => void;
}

const RegionContext = createContext<RegionState | null>(null);

export function RegionProvider({ children }: { children: React.ReactNode }) {
  const [regions, setRegions] = useState<Region[]>([]);
  const [ldongCode, setLdongCode] = useState(DEFAULT_LDONG);
  const { session, mustChangePassword } = useSession();
  const orgCode = session?.org.code ?? null;
  const orgLdongCode = session?.org.ldongCode ?? null;
  // 이 조직으로 이미 기본값을 확정했는지 — 조직이 바뀌면(로그아웃 후 다른
  // 계정 로그인) 다시 확정해야 하므로 "실행 여부"가 아니라 "어느 orgCode로
  // 실행했는지"를 기억한다.
  const appliedOrg = useRef<string | null>(null);
  // 직전 렌더의 orgCode. "로그인돼 있다가 로그아웃됐다"는 전이만 잡으려고 든다 —
  // orgCode 가 null 인 것만 보면 새로고침 직후(세션 확인 전)에도 걸려 저장된 선택이 지워진다.
  const prevOrg = useRef<string | null>(null);

  useEffect(() => {
    // `/api/regions`는 로그인해야 응답한다 — `RegionProvider`는 공개 랜딩
    // (`/`)·로그인 화면에도 걸려 있어(루트 레이아웃), 로그인 전에 무조건
    // 호출하면 401(`UNAUTHENTICATED`)이 그대로 터져 로그인 화면 위에 런타임
    // 에러 화면이 뜬다 — 로그인 아이디를 바꿔 가며 테스트하던 중 재현됐다.
    // 조직이 확인된 뒤에만 부른다.
    // 임시 비밀번호 상태에서는 서버가 이 API를 403(PASSWORD_CHANGE_REQUIRED)으로
    // 막는다 — 그때 부르면 처리되지 않은 에러가 런타임 에러 화면으로 뜨고, 비밀번호를
    // 바꾼 뒤에도 orgCode 가 그대로라 지역 목록을 다시 안 불러 관할 지역 기본값이
    // 적용되지 않았다. 변경이 끝나(mustChangePassword=false) 다시 실행되게 의존성에 둔다.
    if (!orgCode || mustChangePassword) return;
    let alive = true;
    getRegions()
      .then((res) => {
        if (alive) setRegions(res.regions);
      })
      .catch((error: unknown) => {
        // 요청 도중 세션이 끊겼을 수 있다 — 지역 목록 없이도 화면은
        // 정상 동작해야 한다(선택기가 "선택 가능한 지역이 없습니다"로
        // 빈 상태를 보여준다). 그 외 에러는 그대로 드러낸다.
        if (
          error instanceof ApiError &&
          (error.code === "UNAUTHENTICATED" ||
            error.code === "PASSWORD_CHANGE_REQUIRED")
        )
          return;
        throw error;
      });
    return () => {
      alive = false;
    };
  }, [orgCode, mustChangePassword]);

  // 로그아웃하면 저장된 지역 선택을 지운다 — 같은 탭에서 다시 로그인했을 때 이전에 고른 지역이
  // 남아 있으면 시연·검수에서 첫 화면이 매번 달라진다. 다음 로그인은 조직 관할 지역(기본 지역)에서
  // 시작한다. appliedOrg 를 비워야 같은 조직으로 다시 들어와도 기본값 적용 effect 가 다시 돈다.
  useEffect(() => {
    if (prevOrg.current && !orgCode) {
      appliedOrg.current = null;
      Object.keys(sessionStorage)
        .filter((k) => k === STORAGE_KEY || k.startsWith(`${STORAGE_KEY}:`))
        .forEach((k) => sessionStorage.removeItem(k));
    }
    prevOrg.current = orgCode;
  }, [orgCode]);

  useEffect(() => {
    if (!orgCode || regions.length === 0) return;
    // "이 orgCode로 이미 확정했는지"만 본다 — 이전엔 "현재 값이 전역
    // 기본값(춘천)과 다르면 안 건드린다"는 조건도 같이 봤는데, 그러면
    // 새로고침 없이 로그아웃 후 다른 조직으로 로그인했을 때(RegionProvider가
    // 루트에 상주해 다시 마운트되지 않는다) 이전 조직이 남긴 지역값이
    // "이미 뭔가 정해진 값"으로 오판돼 새 조직 기본값 적용을 막아버렸다
    // (곡성 로그인 후 춘천으로 바꿔도 화면이 계속 곡성으로 남던 원인).
    if (appliedOrg.current === orgCode) return;
    appliedOrg.current = orgCode;
    const key = storageKey(orgCode);
    const saved = sessionStorage.getItem(key);
    const savedValid = saved && regions.some((r) => r.ldongCode === saved);
    const orgValid =
      orgLdongCode && regions.some((r) => r.ldongCode === orgLdongCode);
    // 이 조직 안에서 마지막으로 고른 지역이 있으면 그걸, 없으면(첫 로그인)
    // 조직 관할 지역을 기본값으로 삼는다 — 둘 다 없으면(수집 대상 밖 지역)
    // 전역 기본값으로 물러난다.
    const next = savedValid ? saved : orgValid ? orgLdongCode : DEFAULT_LDONG;
    sessionStorage.setItem(key, next);
    setLdongCode(next);
  }, [orgCode, orgLdongCode, regions]);

  const setRegion = useCallback(
    (next: string) => {
      // 빈 값은 "지역 미선택"이다 — 지역을 쓰는 화면이 오류 대신 안내를 보여줘야 한다
      // (대시보드는 미선택이면 지표 대신 안내를, 기회 카드는 전국 카드를 보여준다)
      setLdongCode(next);
      sessionStorage.setItem(storageKey(orgCode), next);
    },
    [orgCode],
  );

  const setArea = useCallback(
    (areaCode: string) => {
      const first = regions.find((r) => areaCodeOf(r.ldongCode) === areaCode);
      if (first) setRegion(first.ldongCode);
    },
    [regions, setRegion],
  );

  const label = useMemo(() => {
    const hit = regions.find((r) => r.ldongCode === ldongCode);
    return hit ? `${hit.areaName} ${hit.sigunguName}` : "지역 선택";
  }, [regions, ldongCode]);

  const value = useMemo(
    () => ({ ldongCode, regions, label, setRegion, setArea }),
    [ldongCode, regions, label, setRegion, setArea],
  );

  return (
    <RegionContext.Provider value={value}>
      {/* `useSearchParams()`는 정적 프리렌더 페이지에서 Suspense 경계를
          요구한다 — 앱 전체를 동적 렌더링으로 끌어내리지 않도록 쿼리 동기화만
          이 작은 자식 하나에 가둔다(화면엔 아무것도 안 그림). */}
      <Suspense fallback={null}>
        <RegionQuerySync regions={regions} setRegion={setRegion} setArea={setArea} />
      </Suspense>
      {children}
    </RegionContext.Provider>
  );
}

/**
 * `?region=`·`?area=` 쿼리를 지역 선택에 반영한다 — 클라이언트 라우팅으로
 * 들어와도(지도 클릭, 기회 알림 "보기") 반응하도록 `useSearchParams()`를 쓴다
 * (`RegionProvider`는 루트 레이아웃에 상주해 페이지 이동으로 다시 마운트되지
 * 않는다 — mount 시점 `window.location.search` 1회만 읽으면 새로고침 없이는
 * 무시된다. 클릭해도 있던 지역 그대로 보이던 원인이었다).
 */
function RegionQuerySync({
  regions,
  setRegion,
  setArea,
}: {
  regions: Region[];
  setRegion: (ldongCode: string) => void;
  setArea: (areaCode: string) => void;
}) {
  const searchParams = useSearchParams();
  const regionParam = searchParams.get("region");
  const areaParam = searchParams.get("area");

  useEffect(() => {
    if (regions.length === 0) return;
    // setState는 effect 본문에서 동기 호출하지 않는다(린트 금지, cascading
    // render) — 마운트 effect와 같은 관례로 콜백 안에서 호출한다.
    Promise.resolve().then(() => {
      if (regionParam && regions.some((r) => r.ldongCode === regionParam)) {
        setRegion(regionParam);
      } else if (areaParam) {
        setArea(areaParam);
      }
    });
  }, [regions, regionParam, areaParam, setRegion, setArea]);

  return null;
}

export function useRegion() {
  const ctx = useContext(RegionContext);
  if (!ctx) throw new Error("useRegion 은 RegionProvider 안에서만 쓸 수 있다");
  return ctx;
}
