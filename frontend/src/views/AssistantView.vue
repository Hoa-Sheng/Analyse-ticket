<script setup lang="ts">
import { nextTick, useTemplateRef, watch } from 'vue'
import BaseButton from '@/components/BaseButton.vue'
import FormField from '@/components/FormField.vue'
import SourceList from '@/components/SourceList.vue'
import StateBlock from '@/components/StateBlock.vue'
import { usePageTitle } from '@/composables/usePageTitle'
import { useAssistantStore } from '@/stores/assistant'
import { keepPunctuation } from '@/utils/format'

usePageTitle('Assistant')
const s = useAssistantStore()
const list = useTemplateRef('list')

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
    <header class="flex flex-col gap-2">
      <h1 class="text-2xl font-bold">Assistant</h1>
      <p>Pose une question sur les produits, la TVA ou les accords fournisseurs.</p>
    </header>

    <ol v-if="s.exchanges.length" ref="list" aria-live="polite" class="flex flex-col gap-4">
      <li
        v-for="(e, i) in s.exchanges"
        :key="i"
        class="bg-surface border-trait rounded-control flex flex-col gap-3 border p-4"
      >
        <p class="font-bold break-words">{{ e.question }}</p>
        <p class="break-words whitespace-pre-wrap">{{ e.reply.answer }}</p>
        <div v-if="e.reply.missing.length" class="border-chene flex flex-col gap-3 border-l-4 pl-4">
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
        <SourceList :sources="e.reply.sources" />
      </li>
    </ol>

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

    <form class="flex flex-col gap-3" @submit.prevent="s.ask()">
      <FormField id="question" label="Ta question" required>
        <template #default="slot">
          <textarea
            :id="slot.id"
            v-model="s.question"
            class="field-control field-sizing-content min-h-24 py-2"
            maxlength="1000"
            placeholder="Quelle TVA pour une porte d’entrée alu ?"
          />
        </template>
      </FormField>
      <div class="flex flex-col gap-3 sm:flex-row">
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
