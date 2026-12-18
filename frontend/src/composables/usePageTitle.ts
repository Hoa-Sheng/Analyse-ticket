import { toValue, watchEffect, type MaybeRefOrGetter } from 'vue'
import { APP_NAME } from '@/constants/labels'

export function usePageTitle(title: MaybeRefOrGetter<string>) {
  watchEffect(() => {
    document.title = `${toValue(title)} · ${APP_NAME}`
  })
}
