import { paths } from '@/shared/routing/paths';
import { ShellLayout } from './ShellLayout';

export const UserLayout = () => (
  <ShellLayout area="user" namespace="common" homePath={paths.home} />
);
