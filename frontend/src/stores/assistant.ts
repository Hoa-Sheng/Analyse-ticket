import { defineStore } from 'pinia'
import { ref, shallowRef } from 'vue'
import { ApiError, askAssistant, type AssistantReply } from '@/api'

/** La conversation reste affichée quand Bruno va voir un ticket et revient. */
export const useAssistantStore = defineStore('assistant', () => {
  const question = ref('')
  const exchanges = ref<{ question: string; reply: AssistantReply }[]>([])
  const pending = ref<string | null>(null)
  const error = shallowRef<ApiError | null>(null)
  let conversationId: string | null = null
  let controller: AbortController | null = null

  /** La question reste dans le champ tant qu'elle n'a pas reçu de réponse. */
  async function ask(text = question.value) {
    const asked = text.trim()
    if (!asked || pending.value) return
    const mine = (controller = new AbortController())
    pending.value = asked
    error.value = null
    try {
      const reply = await askAssistant(asked, conversationId, mine.signal)
      conversationId = reply.conversation_id
      exchanges.value.push({ question: asked, reply })
      if (question.value.trim() === asked) question.value = ''
    } catch (e) {
      if (mine.signal.aborted) return
      if (!(e instanceof ApiError)) throw e
      if (e.code === 'conversation_inconnue') conversationId = null
      question.value ||= asked
      error.value = e
    } finally {
      pending.value = null
    }
  }
  const cancel = () => controller?.abort()

  function restart() {
    conversationId = null
    exchanges.value = []
    error.value = null
  }

  return { question, exchanges, pending, error, ask, cancel, restart }
})
