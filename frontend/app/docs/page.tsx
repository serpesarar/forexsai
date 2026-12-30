import { redirect } from "next/navigation";

/** Eski belge sayfasındaki bütün bağlantılar boştu; yardım sayfası onun yerini aldı. */
export default function DocsPage() {
  redirect("/help");
}
