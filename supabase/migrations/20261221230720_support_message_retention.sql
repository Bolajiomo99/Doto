-- The privacy policy promises support messages are kept for at most 12 months.
create extension if not exists pg_cron;

select cron.schedule(
  'delete-old-support-messages',
  '17 3 * * *',
  $$delete from public.support_messages where created_at < now() - interval '12 months'$$
);
