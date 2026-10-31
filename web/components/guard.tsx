import { ArrowRight } from 'lucide-react';
import Link from 'next/link';
import { type ReactNode } from 'react';
import { type Me } from '@/lib/contracts';
import { Empty } from './ui';
export function Guard({ me, children }: { me: Me | null; children: ReactNode }) {
  return me ? (
    <>{children}</>
  ) : (
    <Empty title="Your care stays private">
      Sign in or create a patient account to continue.
      <p>
        <Link className="button primary" href="/sign-in">
          Sign in securely <ArrowRight size={17} />
        </Link>
      </p>
    </Empty>
  );
}
