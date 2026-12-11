import { AddressBook } from '@/components/account/address-book'
import { usePageTitle } from '@/lib/use-page-title'

export default function AddressesPage() {
  usePageTitle('Addresses')

  return <AddressBook />
}
