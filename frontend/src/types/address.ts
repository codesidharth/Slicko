export type AddressType = 'shipping' | 'billing' | 'both'

/** Exactly what `GET /auth/addresses/` returns. */
export interface Address {
  id: string
  label: string | null
  full_name: string
  phone: string
  line1: string
  line2: string | null
  landmark: string | null
  city: string
  state: string
  state_code: string
  postal_code: string
  country_code: string
  address_type: AddressType
  is_default_shipping: boolean
  is_default_billing: boolean
  delivery_instructions: string | null
  gstin: string | null
  created_at: string
  updated_at: string
}

/** Form values (everything is a string; blank optional fields are sent as null). */
export interface AddressInput {
  label: string
  full_name: string
  phone: string
  line1: string
  line2: string
  landmark: string
  city: string
  state: string
  state_code: string
  postal_code: string
  address_type: AddressType
  delivery_instructions: string
  gstin: string
}

/** Body of POST / PATCH `/auth/addresses/`. Defaults are changed only through the set-default endpoints. */
export interface AddressPayload {
  label: string | null
  full_name: string
  phone: string
  line1: string
  line2: string | null
  landmark: string | null
  city: string
  state: string
  state_code: string
  postal_code: string
  address_type: AddressType
  delivery_instructions: string | null
  gstin: string | null
}
