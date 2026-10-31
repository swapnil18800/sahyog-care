import { createServerClient } from '@supabase/ssr';
import { cookies } from 'next/headers';
export async function serverSupabase() {
  const store = await cookies();
  return createServerClient(
    (process.env.SUPABASE_INTERNAL_URL || process.env.NEXT_PUBLIC_SUPABASE_URL)!,
    process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY!,
    {
      cookieOptions: { name: 'sahyog-demo-auth' },
      cookies: {
        getAll() {
          return store.getAll();
        },
        setAll(items) {
          try {
            items.forEach(({ name, value, options }) =>
              store.set(name, value, options),
            );
          } catch {
            /* Server component: proxy refreshes cookies. */
          }
        },
      },
    },
  );
}
