import { normalizePhone } from '@/lib/validation'
import type { Address, AddressInput, AddressPayload } from '@/types/address'

export const emptyAddress: AddressInput = {
  label: '',
  full_name: '',
  phone: '',
  line1: '',
  line2: '',
  landmark: '',
  city: '',
  state: '',
  state_code: '',
  postal_code: '',
  address_type: 'both',
  delivery_instructions: '',
  gstin: '',
}

export function addressToInput(address: Address): AddressInput {
  return {
    label: address.label ?? '',
    full_name: address.full_name,
    phone: address.phone,
    line1: address.line1,
    line2: address.line2 ?? '',
    landmark: address.landmark ?? '',
    city: address.city,
    state: address.state,
    state_code: address.state_code,
    postal_code: address.postal_code,
    address_type: address.address_type,
    delivery_instructions: address.delivery_instructions ?? '',
    gstin: address.gstin ?? '',
  }
}

const blankToNull = (value: string) => (value.trim() ? value.trim() : null)

/** Same cleaning the server does (trim, +91 for 10-digit numbers, uppercase GSTIN, blank optional -> null). */
export function inputToPayload(values: AddressInput): AddressPayload {
  return {
    label: blankToNull(values.label),
    full_name: values.full_name.trim(),
    phone: normalizePhone(values.phone) ?? values.phone.trim(),
    line1: values.line1.trim(),
    line2: blankToNull(values.line2),
    landmark: blankToNull(values.landmark),
    city: values.city.trim(),
    state: values.state.trim(),
    state_code: values.state_code,
    postal_code: values.postal_code.trim(),
    address_type: values.address_type,
    delivery_instructions: blankToNull(values.delivery_instructions),
    gstin: values.gstin.trim() ? values.gstin.trim().toUpperCase() : null,
  }
}
