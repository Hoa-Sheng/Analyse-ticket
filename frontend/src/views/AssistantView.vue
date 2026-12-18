<script setup lang="ts">
import { nextTick, useTemplateRef, watch } from 'vue'
import BaseButton from '@/components/BaseButton.vue'
import BasePanel from '@/components/BasePanel.vue'
import FormField from '@/components/FormField.vue'
import PageHeader from '@/components/PageHeader.vue'
import SourceList from '@/components/SourceList.vue'
import StateBlock from '@/components/StateBlock.vue'
import { usePageTitle } from '@/composables/usePageTitle'
import { useAssistantStore } from '@/stores/assistant'
import { keepPunctuation } from '@/utils/format'

usePageTitle('Assistant')
const s = useAssistantStore()
const list = useTemplateRef('list')
const field = useTemplateRef('field')

const EXAMPLES = [
  'Quel taux de TVA pour une porte d’entrée alu dans un logement de 10 ans ?',
  'Quels volets roulants électriques y a-t-il au catalogue ?',
  'Que prévoit l’accord fournisseur pour une commande de fenêtres ?',
]
// L'exemple remplit le champ sans l'envoyer : Bruno le relit ou le change.
function fillExample(text: string) {
  s.question = text
  field.value?.focus()
}

// La réponse arrive parfois une minute plus tard : on l'amène à l'écran.
watch(
  () => s.exchanges.length,
  async (now, before) => {
    if (now <= before) return
    await nextTick()
    list.value?.lastElementChild?.scrollIntoView?.({ block: 'start' })
  },
)
</script>

<template>
  <div class="flex flex-col gap-6">
    <PageHeader
      title="Assistant"
      subtitle="Pose une question sur les produits, la TVA ou les accords fournisseurs."
    />

    <BasePanel v-if="s.exchanges.length" title="Conversation">
      <ol ref="list" aria-live="polite" class="flex flex-col gap-6">
        <li v-for="(e, i) in s.exchanges" :key="i" class="flex flex-col gap-4">
          <div
            class="bg-cordeau-pale text-ardoise rounded-panel ml-auto flex max-w-[90%] flex-col rounded-br-badge px-4 py-3 sm:max-w-[75%]"
          >
            <p class="sr-only">Toi</p>
            <p class="break-words whitespace-pre-wrap">{{ e.question }}</p>
          </div>
          <div class="flex max-w-[95%] items-start gap-3 sm:max-w-[85%]">
            <span
              aria-hidden="true"
              class="bg-cordeau-pale text-cordeau flex size-9 shrink-0 items-center justify-center rounded-full"
            >
              <svg
                viewBox="0 0 24 24"
                class="size-5"
                fill="none"
                stroke="currentColor"
                stroke-width="2"
                stroke-linecap="round"
                stroke-linejoin="round"
              >
                <path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z" />
                <path d="M19 17l.8 2.2L22 20l-2.2.8L19 23l-.8-2.2L16 20l2.2-.8z" />
              </svg>
            </span>
            <div
              class="bg-craie border-trait rounded-panel rounded-tl-badge flex min-w-0 flex-1 flex-col gap-3 border px-4 py-3"
            >
              <p class="text-ardoise-claire text-xs font-bold">L’assistant</p>
              <p class="break-words whitespace-pre-wrap">{{ e.reply.answer }}</p>
              <div
                v-if="e.reply.missing.length"
                class="border-chene bg-chene-pale rounded-control flex flex-col gap-3 border-l-4 p-3"
              >
                <p class="text-chene font-bold">Il manque une information pour conclure</p>
                <div v-for="m in e.reply.missing" :key="m.information" class="flex flex-col gap-2">
                  <p>{{ keepPunctuation(m.question) }}</p>
                  <div
                    v-if="i === s.exchanges.length - 1 && m.choices.length"
                    class="flex flex-wrap gap-2"
                  >
                    <BaseButton
                      v-for="choice in m.choices"
                      :key="choice.label"
                      class="wrap-anywhere"
                      variant="secondary"
                      :disabled="s.pending !== null"
                      @click="s.ask(`${m.question} ${choice.label}.`)"
                    >
                      {{ choice.label }}
                    </BaseButton>
                  </div>
                </div>
              </div>
              <div class="border-trait border-t pt-3">
                <SourceList :sources="e.reply.sources" />
              </div>
            </div>
          </div>
        </li>
      </ol>
    </BasePanel>
    <BasePanel v-else-if="!s.pending" title="Pour commencer">
      <div class="flex flex-col gap-3">
        <p>Choisis un exemple pour remplir le champ, ou écris ta propre question.</p>
        <ul class="flex flex-col gap-2">
          <li v-for="example in EXAMPLES" :key="example">
            <BaseButton
              variant="secondary"
              class="w-full justify-start py-2 text-left"
              @click="fillExample(example)"
            >
              {{ example }}
            </BaseButton>
          </li>
        </ul>
      </div>
    </BasePanel>

    <StateBlock
      v-if="s.pending"
      kind="loading"
      title="L’assistant cherche"
      text="Ça peut prendre plus d’une minute."
    >
      <template #action>
        <p class="mb-3 break-words">{{ s.pending }}</p>
        <BaseButton variant="secondary" @click="s.cancel">Annuler</BaseButton>
      </template>
    </StateBlock>
    <StateBlock
      v-if="s.error"
      kind="error"
      title="Pas de réponse"
      :text="`${s.error.message} Ta question est gardée.`"
    />

    <!-- Le champ reste en bas de l'écran, sauf si l'écran est trop bas pour lire la réponse. -->
    <form
      class="bg-surface border-trait rounded-panel bottom-[calc(4.5rem+env(safe-area-inset-bottom))] flex flex-col gap-3 border p-3 [@media(min-height:40rem)]:sticky lg:bottom-4 lg:flex-row lg:items-end"
      @submit.prevent="s.ask()"
    >
      <FormField id="question" label="Ta question" required class="lg:flex-1">
        <template #default="slot">
          <textarea
            :id="slot.id"
            ref="field"
            v-model="s.question"
            class="field-control field-sizing-content max-h-40 min-h-16 py-2"
            maxlength="1000"
            placeholder="Quelle TVA pour une porte d’entrée alu ?"
          />
        </template>
      </FormField>
      <div class="flex flex-col gap-2 sm:flex-row lg:shrink-0">
        <BaseButton type="submit" :disabled="!s.question.trim() || s.pending !== null">
          Poser la question
        </BaseButton>
        <BaseButton
          v-if="s.exchanges.length"
          variant="secondary"
          :disabled="s.pending !== null"
          @click="s.restart"
        >
          Nouvelle conversation
        </BaseButton>
      </div>
    </form>
  </div>
</template>
