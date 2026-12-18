<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { login, type Session } from '@/api'
import BaseButton from '@/components/BaseButton.vue'
import BasePanel from '@/components/BasePanel.vue'
import BrandMark from '@/components/BrandMark.vue'
import FormField from '@/components/FormField.vue'
import PageHeader from '@/components/PageHeader.vue'
import StateBlock from '@/components/StateBlock.vue'
import { usePageTitle } from '@/composables/usePageTitle'
import { useRequest } from '@/composables/useRequest'
import { safePath } from '@/utils/safePath'

usePageTitle('Connexion')
const route = useRoute()
const router = useRouter()

const identifier = ref('')
const password = ref('')
const { error, loading, run } = useRequest<Session>()

async function submit() {
  await run(() => login(identifier.value, password.value))
  if (!error.value) await router.replace(safePath(route.query.suite))
}
</script>

<template>
  <div class="mx-auto flex max-w-md flex-col gap-6 sm:pt-10">
    <BrandMark class="bg-ardoise text-surface rounded-panel shadow-panel px-5 py-4" />
    <PageHeader title="Connexion" subtitle="Connecte-toi pour accéder aux tickets." />
    <BasePanel title="Tes identifiants">
      <form class="flex flex-col gap-4" @submit.prevent="submit">
        <FormField id="identifiant" label="Identifiant" required>
          <template #default="slot">
            <input
              :id="slot.id"
              v-model="identifier"
              class="field-control"
              type="text"
              autocomplete="username"
              required
            />
          </template>
        </FormField>
        <FormField id="mot-de-passe" label="Mot de passe" required>
          <template #default="slot">
            <input
              :id="slot.id"
              v-model="password"
              class="field-control"
              type="password"
              autocomplete="current-password"
              required
            />
          </template>
        </FormField>
        <StateBlock v-if="error" kind="error" title="Connexion impossible" :text="error.message" />
        <BaseButton type="submit" :loading="loading">Se connecter</BaseButton>
      </form>
    </BasePanel>
  </div>
</template>
