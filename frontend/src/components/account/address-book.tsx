import { AnimatePresence, motion } from 'motion/react'
import { useCallback, useEffect, useState } from 'react'
import { MapPin, Pencil, Plus, Trash2 } from 'lucide-react'
import { toast } from 'sonner'
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import { Skeleton } from '@/components/ui/skeleton'
import { ApiErrorState } from '@/components/feedback/api-error-state'
import { ConfirmDialog } from '@/components/feedback/confirm-dialog'
import { Reveal } from '@/components/motion/reveal'
import { addressApi } from '@/lib/api/account-api'
import { ApiError, NETWORK_ERROR_MESSAGE } from '@/lib/api/errors'
import type { Address, AddressPayload } from '@/types/address'
import { addressToInput, emptyAddress } from './address-helpers'
import { AddressForm } from './address-form'

const typeLabel = { both: 'Shipping & billing', shipping: 'Shipping', billing: 'Billing' }

type Action = 'shipping' | 'billing'

function AddressSkeletons() {
  return (
    <ul className="grid gap-4 md:grid-cols-2" aria-busy="true" aria-label="Loading your addresses">
      {[0, 1].map((key) => (
        <li key={key} className="flex flex-col gap-5 rounded-3xl border border-border bg-card p-6">
          <div className="flex items-start justify-between gap-3">
            <div className="flex flex-col gap-2">
              <Skeleton className="h-5 w-28" />
              <Skeleton className="h-3 w-20" />
            </div>
            <Skeleton className="h-6 w-24 rounded-full" />
          </div>
          <div className="flex flex-col gap-2">
            <Skeleton className="h-4 w-40" />
            <Skeleton className="h-4 w-56" />
            <Skeleton className="h-4 w-48" />
            <Skeleton className="h-4 w-32" />
          </div>
          <div className="flex gap-2 border-t border-border pt-4">
            <Skeleton className="h-9 w-16 rounded-full" />
            <Skeleton className="h-9 w-20 rounded-full" />
          </div>
        </li>
      ))}
    </ul>
  )
}

export function AddressBook() {
  const [addresses, setAddresses] = useState<Address[] | null>(null)
  const [loadError, setLoadError] = useState<unknown>(null)
  const [editing, setEditing] = useState<Address | 'new' | null>(null)
  const [saving, setSaving] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState<Address | null>(null)
  const [deleting, setDeleting] = useState(false)
  const [busy, setBusy] = useState<string | null>(null) // `${id}:${action}`
  const [status, setStatus] = useState('')

  const [attempt, setAttempt] = useState(0)

  /** Re-fetch after a change. Used from event handlers; the first load is the effect below. */
  const load = useCallback(async () => {
    try {
      setAddresses(await addressApi.list())
      setLoadError(null)
    } catch (error) {
      setLoadError(error)
    }
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    addressApi
      .list(controller.signal)
      .then((list) => {
        setAddresses(list)
        setLoadError(null)
      })
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === 'AbortError') return
        setLoadError(error)
      })
    return () => controller.abort()
  }, [attempt])

  function retry() {
    setLoadError(null)
    setAddresses(null)
    setAttempt((count) => count + 1)
  }

  /** Toast for a failed action. 404 = it vanished elsewhere, so refresh. 401 is handled by the session guard. */
  function reportActionError(error: unknown, fallback: string) {
    if (!(error instanceof ApiError)) return void toast.error(fallback)
    if (error.isUnauthorized) return
    if (error.isNotFound) {
      toast.error('That address no longer exists.')
      void load()
      return
    }
    toast.error(error.isNetwork ? NETWORK_ERROR_MESSAGE : error.message)
  }

  async function save(payload: AddressPayload) {
    const target = editing
    if (target === null) return
    setSaving(true)
    try {
      if (target === 'new') {
        await addressApi.create(payload)
        toast.success('Address added.')
        setStatus('Address added.')
      } else {
        await addressApi.update(target.id, payload)
        toast.success('Address updated.')
        setStatus('Address updated.')
      }
      setEditing(null)
      await load()
    } catch (error) {
      if (error instanceof ApiError && (error.isNotFound || error.isForbidden || error.isUnauthorized)) {
        setEditing(null)
        reportActionError(error, 'Could not save the address.')
        return
      }
      throw error // the form shows field errors and messages
    } finally {
      setSaving(false)
    }
  }

  async function confirmDelete() {
    if (!deleteTarget) return
    setDeleting(true)
    try {
      await addressApi.remove(deleteTarget.id)
      toast.success('Address removed.')
      setStatus('Address removed.')
      setDeleteTarget(null)
      await load() // a default may have moved to another address
    } catch (error) {
      setDeleteTarget(null)
      reportActionError(error, 'Could not remove the address.')
    } finally {
      setDeleting(false)
    }
  }

  async function makeDefault(address: Address, kind: Action) {
    setBusy(`${address.id}:${kind}`)
    try {
      if (kind === 'shipping') await addressApi.setDefaultShipping(address.id)
      else await addressApi.setDefaultBilling(address.id)
      toast.success(`Default ${kind} address updated.`)
      setStatus(`Default ${kind} address updated.`)
      await load()
    } catch (error) {
      reportActionError(error, `Could not update the default ${kind} address.`)
    } finally {
      setBusy(null)
    }
  }

  const loading = addresses === null && loadError === null

  return (
    <div className="flex flex-col gap-8">
      <Reveal className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div className="flex flex-col gap-2">
          <p className="font-mono text-xs tracking-widest text-muted-foreground uppercase">Address book</p>
          <h1 className="text-3xl font-semibold tracking-tight text-foreground md:text-4xl">Where should we deliver?</h1>
        </div>
        <button
          type="button"
          onClick={() => setEditing('new')}
          disabled={loading || loadError !== null}
          className="inline-flex h-11 w-fit items-center gap-2 rounded-full bg-primary px-5 text-sm font-medium text-primary-foreground transition-transform hover:scale-[1.02] active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-60 disabled:hover:scale-100"
        >
          <Plus className="size-4" aria-hidden="true" />
          Add address
        </button>
      </Reveal>

      <p className="sr-only" role="status" aria-live="polite">
        {status}
      </p>

      {loading && <AddressSkeletons />}

      {loadError !== null && <ApiErrorState error={loadError} onRetry={retry} />}

      {addresses !== null && addresses.length === 0 && (
        <Reveal className="flex flex-col items-center gap-4 rounded-3xl border border-dashed border-input bg-card px-6 py-16 text-center">
          <span className="flex size-14 items-center justify-center rounded-2xl bg-muted">
            <MapPin className="size-6 text-foreground" aria-hidden="true" />
          </span>
          <div className="flex flex-col gap-1">
            <h2 className="text-lg font-medium text-foreground">No saved addresses</h2>
            <p className="max-w-sm text-sm leading-relaxed text-muted-foreground">
              Add home, work or gift addresses so checkout takes seconds.
            </p>
          </div>
          <button
            type="button"
            onClick={() => setEditing('new')}
            className="mt-2 inline-flex h-11 items-center gap-2 rounded-full bg-ink px-5 text-sm font-medium text-ink-foreground"
          >
            <Plus className="size-4" aria-hidden="true" />
            Add your first address
          </button>
        </Reveal>
      )}

      {addresses !== null && addresses.length > 0 && (
        <ul className="grid gap-4 md:grid-cols-2">
          <AnimatePresence initial={false}>
            {addresses.map((address) => {
              const rowBusy = busy?.startsWith(`${address.id}:`) ?? false
              const canShip = address.address_type !== 'billing'
              const canBill = address.address_type !== 'shipping'
              return (
                <motion.li
                  key={address.id}
                  layout
                  initial={{ opacity: 0, scale: 0.97 }}
                  animate={{ opacity: 1, scale: 1 }}
                  exit={{ opacity: 0, scale: 0.97 }}
                  transition={{ duration: 0.25 }}
                  aria-busy={rowBusy || undefined}
                  className="flex flex-col gap-5 rounded-3xl border border-border bg-card p-6"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex flex-col gap-1">
                      <h2 className="text-base font-medium text-foreground">{address.label || address.full_name}</h2>
                      <p className="text-xs text-muted-foreground">{typeLabel[address.address_type]}</p>
                    </div>
                    <div className="flex flex-wrap justify-end gap-1.5">
                      {address.is_default_shipping && (
                        <span className="rounded-full bg-accent px-2.5 py-1 text-[11px] font-medium text-accent-foreground">Default shipping</span>
                      )}
                      {address.is_default_billing && (
                        <span className="rounded-full bg-muted px-2.5 py-1 text-[11px] font-medium text-foreground">Default billing</span>
                      )}
                    </div>
                  </div>

                  <address className="flex flex-col gap-0.5 text-sm leading-relaxed text-muted-foreground not-italic">
                    <span className="text-foreground">{address.full_name}</span>
                    <span>{[address.line1, address.line2].filter(Boolean).join(', ')}</span>
                    {address.landmark && <span>{`Near ${address.landmark}`}</span>}
                    <span>{`${address.city}, ${address.state} ${address.postal_code}`}</span>
                    <span>{address.phone}</span>
                    {address.gstin && <span className="font-mono text-xs">{`GSTIN ${address.gstin}`}</span>}
                    {address.delivery_instructions && (
                      <span className="mt-2 rounded-xl bg-muted px-3 py-2 text-xs">{address.delivery_instructions}</span>
                    )}
                  </address>

                  <div className="mt-auto flex flex-wrap items-center gap-2 border-t border-border pt-4">
                    <button
                      type="button"
                      onClick={() => setEditing(address)}
                      disabled={rowBusy}
                      aria-label={`Edit ${address.label || address.full_name}`}
                      className="inline-flex h-9 items-center gap-1.5 rounded-full px-3 text-sm text-foreground hover:bg-muted disabled:opacity-60"
                    >
                      <Pencil className="size-3.5" aria-hidden="true" />
                      Edit
                    </button>
                    <button
                      type="button"
                      onClick={() => setDeleteTarget(address)}
                      disabled={rowBusy}
                      aria-label={`Remove ${address.label || address.full_name}`}
                      className="inline-flex h-9 items-center gap-1.5 rounded-full px-3 text-sm text-foreground hover:bg-muted disabled:opacity-60"
                    >
                      <Trash2 className="size-3.5" aria-hidden="true" />
                      Remove
                    </button>
                    <div className="ml-auto flex flex-wrap gap-1">
                      {canShip && !address.is_default_shipping && (
                        <button
                          type="button"
                          onClick={() => makeDefault(address, 'shipping')}
                          disabled={rowBusy}
                          className="h-9 rounded-full px-3 text-sm text-primary hover:bg-accent disabled:opacity-60"
                        >
                          {busy === `${address.id}:shipping` ? 'Updating…' : 'Set as default shipping'}
                        </button>
                      )}
                      {canBill && !address.is_default_billing && (
                        <button
                          type="button"
                          onClick={() => makeDefault(address, 'billing')}
                          disabled={rowBusy}
                          className="h-9 rounded-full px-3 text-sm text-primary hover:bg-accent disabled:opacity-60"
                        >
                          {busy === `${address.id}:billing` ? 'Updating…' : 'Set as default billing'}
                        </button>
                      )}
                    </div>
                  </div>
                </motion.li>
              )
            })}
          </AnimatePresence>
        </ul>
      )}

      <Sheet open={editing !== null} onOpenChange={(open) => !open && !saving && setEditing(null)}>
        <SheetContent side="right" className="w-full overflow-y-auto bg-background sm:max-w-lg">
          <SheetHeader className="px-6 pt-6">
            <SheetTitle className="text-2xl font-semibold tracking-tight">{editing === 'new' ? 'Add address' : 'Edit address'}</SheetTitle>
            <SheetDescription>Fields marked required are needed to deliver your order accurately.</SheetDescription>
          </SheetHeader>
          <div className="px-6 pb-8">
            {editing !== null && (
              <AddressForm
                key={editing === 'new' ? 'new' : editing.id}
                initial={editing === 'new' ? emptyAddress : addressToInput(editing)}
                submitLabel={editing === 'new' ? 'Save address' : 'Save changes'}
                onSubmit={save}
              />
            )}
          </div>
        </SheetContent>
      </Sheet>

      <ConfirmDialog
        open={deleteTarget !== null}
        title="Remove this address?"
        description={
          deleteTarget
            ? `${deleteTarget.label || deleteTarget.full_name} at ${deleteTarget.line1}, ${deleteTarget.city} will be removed from your address book.${
                deleteTarget.is_default_shipping || deleteTarget.is_default_billing
                  ? ' Another address will take over as your default.'
                  : ''
              }`
            : ''
        }
        confirmLabel="Remove address"
        pendingLabel="Removing…"
        destructive
        pending={deleting}
        onConfirm={confirmDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  )
}
