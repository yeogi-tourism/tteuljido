import { redirect } from "next/navigation";

/**
 * 루트(`/`) — 소개 화면 없이 곧장 로그인 화면으로 보낸다. 제출한 서비스 URL 이 첫 화면에서 로그인을
 * 바로 보여 주도록 한다. 로그인하면 `next` 로 홈에 들어간다.
 */
export default function RootPage() {
  redirect("/login?next=/home");
}
