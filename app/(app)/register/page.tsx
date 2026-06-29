import { RedirectIfAuthenticated } from "@/components/auth/redirect-if-authenticated";
import { SignUpForm } from "@/components/auth/sign-up-form";
import { PageHeader } from "@/components/layout/page-header";

export default function RegisterPage() {
  return (
    <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
      <PageHeader
        title="Create account"
        description="Register your farm profile on CocoaGuard."
      />
      <RedirectIfAuthenticated>
        <SignUpForm />
      </RedirectIfAuthenticated>
    </main>
  );
}
