<template>
  <div class="flex flex-col gap-4">
    <div class="flex items-center justify-between">
      <h1 class="text-xl font-semibold text-gray-900">My applications</h1>
      <Button label="New Application" @click="router.push({ name: 'Apply' })" />
    </div>

    <LoadingText v-if="applications.loading" />
    <ErrorMessage
      v-else-if="applications.error"
      :message="applications.error"
    />
    <div
      v-else-if="!applications.data?.length"
      class="rounded-lg border bg-white p-6 text-center text-sm text-gray-600"
    >
      You have not applied yet.
    </div>

    <button
      v-for="application in applications.data"
      v-else
      :key="application.name"
      type="button"
      class="flex items-center justify-between rounded-lg border bg-white p-4 text-left hover:bg-gray-50"
      @click="
        router.push({ name: 'Application', params: { name: application.name } })
      "
    >
      <div>
        <div class="font-medium text-gray-900">
          {{ application.admission_register }}
        </div>
        <div class="mt-1 text-sm text-gray-600">
          {{ application.name }}
          <span v-if="application.course"> · {{ application.course }}</span>
          <span v-if="application.submitted_on">
            · Submitted {{ formatDate(application.submitted_on) }}
          </span>
        </div>
      </div>
      <Badge
        :label="application.application_status"
        :theme="STATUS_THEMES[application.application_status] || 'gray'"
      />
    </button>
  </div>
</template>

<script setup>
import { useRouter } from 'vue-router'
import {
  Badge,
  Button,
  ErrorMessage,
  LoadingText,
  createResource,
} from 'frappe-ui'
import { ADMISSIONS_API, STATUS_THEMES, formatDate } from '@/utils/apply'

const router = useRouter()

const applications = createResource({
  url: `${ADMISSIONS_API}.get_my_applications`,
  method: 'GET',
  auto: true,
})
</script>
