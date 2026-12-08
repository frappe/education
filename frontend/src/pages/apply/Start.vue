<template>
  <div class="flex flex-col gap-4">
    <LoadingText v-if="form.loading" />
    <ErrorMessage v-else-if="form.error" :message="form.error" />
    <template v-else-if="form.data">
      <div>
        <h1 class="text-xl font-semibold text-gray-900">
          {{ form.data.title }}
        </h1>
        <p class="mt-1 text-sm text-gray-600">
          {{ form.data.academic_year }} · Closes on
          {{ formatDate(form.data.end_date) }}
        </p>
      </div>

      <div
        v-if="form.data.instructions"
        class="prose prose-sm max-w-none rounded-lg border bg-white p-4"
        v-html="form.data.instructions"
      />

      <div
        v-if="isLoggedIn"
        class="rounded-lg border bg-white p-4 text-sm text-gray-700"
      >
        <ErrorMessage v-if="create.error" :message="create.error" />
        <LoadingText v-else text="Opening your application..." />
      </div>

      <div v-else class="flex flex-col gap-4 rounded-lg border bg-white p-4">
        <template v-if="step === 'details'">
          <p class="text-sm text-gray-700">
            Enter your name and email. We will send you a code to confirm the
            email address.
          </p>
          <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <FormControl
              v-model="details.first_name"
              label="First Name"
              required
            />
            <FormControl v-model="details.last_name" label="Last Name" />
          </div>
          <FormControl
            v-model="details.email"
            type="email"
            label="Email"
            required
          />
          <ErrorMessage :message="sendCode.error" />
          <div class="flex items-center justify-between">
            <a :href="loginUrl" class="text-sm text-gray-700 hover:underline">
              I already have an account
            </a>
            <Button
              variant="solid"
              label="Send Code"
              :loading="sendCode.loading"
              :disabled="!details.first_name || !details.email"
              @click="sendCode.submit({ ...details })"
            />
          </div>
        </template>

        <template v-else>
          <p class="text-sm text-gray-700">
            We sent a 6-digit code to <b>{{ details.email }}</b
            >. It expires in 10 minutes.
          </p>
          <FormControl
            v-model="code"
            label="Code"
            inputmode="numeric"
            autocomplete="one-time-code"
            maxlength="6"
          />
          <ErrorMessage :message="verify.error" />
          <div class="flex items-center justify-between">
            <Button
              variant="ghost"
              label="Change email"
              @click="step = 'details'"
            />
            <Button
              variant="solid"
              label="Continue"
              :loading="verify.loading"
              :disabled="code.length !== 6"
              @click="verify.submit({ email: details.email, code })"
            />
          </div>
        </template>
      </div>
    </template>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Button,
  ErrorMessage,
  FormControl,
  LoadingText,
  createResource,
} from 'frappe-ui'
import { sessionStore } from '@/stores/session'
import { ADMISSIONS_API, AUTH_API, formatDate } from '@/utils/apply'

const props = defineProps({
  register: { type: String, required: true },
})

const route = useRoute()
const router = useRouter()
const { isLoggedIn } = sessionStore()

const step = ref('details')
const details = reactive({ first_name: '', last_name: '', email: '' })
const code = ref('')
const loginUrl = `/login?redirect-to=${encodeURIComponent(
  window.location.pathname
)}`

const form = createResource({
  url: `${ADMISSIONS_API}.get_application_form`,
  method: 'GET',
  params: { admission_register: props.register },
  auto: true,
})

const create = createResource({
  url: `${ADMISSIONS_API}.create_application`,
  onSuccess(name) {
    router.replace({ name: 'Application', params: { name } })
  },
})

const sendCode = createResource({
  url: `${AUTH_API}.send_verification_code`,
  onSuccess() {
    step.value = 'code'
  },
})

const verify = createResource({
  url: `${AUTH_API}.verify_code`,
  onSuccess(result) {
    if (result.login_required) {
      window.location.href = loginUrl
      return
    }
    // signing in changes the session and the CSRF token, so load the page again
    window.location.reload()
  },
})

onMounted(() => {
  if (isLoggedIn) {
    create.submit({
      admission_register: props.register,
      course: route.query.course || null,
    })
  }
})
</script>
