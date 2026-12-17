<script setup lang="ts">
import BaseButton from './BaseButton.vue'
import StateBlock from './StateBlock.vue'

defineProps<{ message: string; title?: string }>()
defineEmits<{ retry: [] }>()
</script>

<template>
  <StateBlock kind="error" :title="title ?? 'Impossible de charger'" :text="message">
    <template #action>
      <BaseButton variant="secondary" @click="$emit('retry')">Réessayer</BaseButton>
    </template>
  </StateBlock>
</template>
