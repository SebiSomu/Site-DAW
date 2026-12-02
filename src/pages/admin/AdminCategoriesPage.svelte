<script lang="ts">
  import { slugify } from '../../lib/admin'
  import type { AdminCategory, AdminCategoryInput } from '../../lib/api/admin-types'
  import { api, errorMessage } from '../../lib/api/client'
  import AdminGate from '../../lib/components/AdminGate.svelte'
  import Seo from '../../lib/components/Seo.svelte'
  import { auth } from '../../lib/stores/auth.svelte'
  import { confirmation } from '../../lib/stores/confirm.svelte'

  interface Draft {
    name: string
    description: string
  }

  let categories = $state<AdminCategory[] | null>(null)
  let drafts = $state<Record<number, Draft>>({})
  let loadError = $state('')
  let actionError = $state('')
  let notice = $state('')
  let busy = $state(false)
  let reloads = $state(0)

  let newName = $state('')
  let newSlug = $state('')
  let newDescription = $state('')

  const isAdmin = $derived(auth.user?.role === 'admin')
  const slugPreview = $derived(newSlug.trim() || slugify(newName))

  $effect(() => {
    if (!isAdmin) return
    void reloads
    loadError = ''
    api
      .get<{ categories: AdminCategory[] }>('/admin/categories')
      .then((body) => show(body.categories))
      .catch((caught: unknown) => (loadError = errorMessage(caught)))
  })

  function show(items: AdminCategory[]): void {
    categories = items
    drafts = Object.fromEntries(items.map((item) => [item.id, { name: item.name, description: item.description }]))
  }

  async function run(action: () => Promise<void>, done: string): Promise<void> {
    busy = true
    actionError = ''
    notice = ''
    try {
      await action()
      notice = done
      reloads += 1
    } catch (caught) {
      actionError = errorMessage(caught)
    } finally {
      busy = false
    }
  }

  async function create(event: SubmitEvent): Promise<void> {
    event.preventDefault()
    const body: AdminCategoryInput = {
      name: newName.trim(),
      slug: newSlug.trim() || null,
      description: newDescription.trim(),
    }
    await run(async () => {
      await api.post('/admin/categories', body)
      newName = ''
      newSlug = ''
      newDescription = ''
    }, `Added the ${body.name} shelf.`)
  }

  async function save(event: SubmitEvent, category: AdminCategory): Promise<void> {
    event.preventDefault()
    const draft = drafts[category.id]
    const body: AdminCategoryInput = { name: draft.name.trim(), slug: null, description: draft.description.trim() }
    await run(() => api.put(`/admin/categories/${category.id}`, body), `Saved the ${body.name} shelf.`)
  }

  async function remove(category: AdminCategory): Promise<void> {
    const confirmed = await confirmation.ask({
      title: `Delete the ${category.name} shelf?`,
      message: 'It will disappear from the shop filters.',
      confirmLabel: 'Delete the shelf',
    })
    if (!confirmed) return
    await run(() => api.delete(`/admin/categories/${category.id}`), `Deleted the ${category.name} shelf.`)
  }

  function jarCount(count: number): string {
    return count === 1 ? '1 jar' : `${count} jars`
  }
</script>

<Seo title="Shelves" description="Add, rename and remove the shop's shelves." noindex />

<AdminGate>
  <section class="page-stack">
    <h1 class="page-title">Shelves</h1>
    <p class="field-hint">Shelves group the jars in the shop. A shelf can only be deleted once it holds no jars.</p>

    {#if actionError}
      <p class="form-error" role="alert">{actionError}</p>
    {/if}
    {#if notice}
      <p class="form-note" role="status">{notice}</p>
    {/if}

    <form class="paper sheet form-grid" onsubmit={create} aria-labelledby="new-shelf">
      <h2 id="new-shelf" class="field-wide">Add a shelf</h2>
      <label class="field">
        Name
        <input required maxlength="80" bind:value={newName} />
      </label>
      <label class="field">
        Web address
        <input maxlength="80" pattern="[a-z0-9]+(-[a-z0-9]+)*" placeholder={slugify(newName)} bind:value={newSlug} />
        <span class="field-hint">/products?category={slugPreview || '…'}</span>
      </label>
      <label class="field field-wide">
        Description
        <textarea rows="2" maxlength="500" bind:value={newDescription}></textarea>
      </label>
      <p class="field-wide">
        <button class="button" type="submit" disabled={busy}>Add the shelf</button>
      </p>
    </form>

    {#if loadError}
      <p class="status status-error" role="alert">{loadError}</p>
    {:else if !categories}
      <p class="status" aria-live="polite">Dusting the shelves…</p>
    {:else}
      <ul class="shelves">
        {#each categories as category (category.id)}
          <li>
            <form class="paper sheet form-grid" onsubmit={(event) => save(event, category)} aria-labelledby={`shelf-${category.id}`}>
              <div class="shelf-head field-wide">
                <h2 id={`shelf-${category.id}`}>{category.name}</h2>
                <a href={`/products?category=${category.slug}`}>{jarCount(category.product_count)} on this shelf</a>
              </div>
              <label class="field">
                Name
                <input required maxlength="80" bind:value={drafts[category.id].name} />
              </label>
              <p class="field">
                Web address
                <span class="field-hint">/products?category={category.slug}</span>
              </p>
              <label class="field field-wide">
                Description
                <textarea rows="2" maxlength="500" bind:value={drafts[category.id].description}></textarea>
              </label>
              <p class="actions field-wide">
                <button class="button" type="submit" disabled={busy}>Save changes</button>
                {#if category.product_count === 0}
                  <button class="button button-quiet" type="button" disabled={busy} onclick={() => remove(category)}>Delete</button>
                {/if}
              </p>
            </form>
          </li>
        {/each}
      </ul>
    {/if}
  </section>
</AdminGate>

<style>
  .shelves {
    display: grid;
    gap: var(--space-md);
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .shelf-head {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    justify-content: space-between;
    gap: var(--space-sm);
  }

  .shelf-head h2 {
    margin: 0;
  }

  .actions {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-sm);
  }
</style>
