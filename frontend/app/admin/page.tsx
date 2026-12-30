import AdminContent from "@/components/admin/AdminContent";
import AuthGuard from "@/components/AuthGuard";

export default function AdminPage() {
  return <AuthGuard><AdminContent /></AuthGuard>;
}
