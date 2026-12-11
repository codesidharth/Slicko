import { AccountPromise } from '@/components/home/account-promise'
import { CategoryTiles } from '@/components/home/category-tiles'
import { DepartmentMarquee } from '@/components/home/department-marquee'
import { Hero } from '@/components/home/hero'
import { usePageTitle } from '@/lib/use-page-title'

export default function HomePage() {
  usePageTitle()

  return (
    <>
      <Hero />
      <DepartmentMarquee />
      <CategoryTiles />
      <AccountPromise />
    </>
  )
}
