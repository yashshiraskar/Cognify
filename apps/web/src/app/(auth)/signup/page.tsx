import Link from "next/link";
import { BrandWordmark } from "@/components/shared/brand-wordmark";
import { AuthForm } from "@/features/auth/auth-form";

export default async function SignupPage({
  searchParams,
}: {
  searchParams: Promise<{ next?: string; error?: string }>;
}) {
  const params = await searchParams;
  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <div className="hidden flex-col justify-between border-r border-white/[0.08] bg-gradient-to-br from-[#1f3127] via-[#131b16] to-frame p-12 lg:flex">
        <BrandWordmark />
        <div className="font-serif text-5xl font-normal uppercase leading-[0.95]">
          START <em className="italic">CLEARER</em>
        </div>
        <div className="font-mono text-[11px] text-[#8fa397]">Supabase Auth</div>
      </div>
      <div className="flex flex-col justify-center px-8 py-12 lg:px-16">
        <Link href="/" className="mb-8 text-xs text-muted hover:text-ivory">
          ← Back to landing
        </Link>
        <AuthForm mode="signup" nextPath={params.next} callbackError={params.error} />
      </div>
    </div>
  );
}

