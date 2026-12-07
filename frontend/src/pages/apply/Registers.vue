<template>
  <div class="flex flex-col gap-4">
    <div>
      <h1 class="text-xl font-semibold text-gray-900">Open admissions</h1>
      <p class="mt-1 text-sm text-gray-600">
        Choose an intake to start your application.
      </p>
    </div>

    <LoadingText v-if="registers.loading" />
    <ErrorMessage v-else-if="registers.error" :message="registers.error" />
    <div
      v-else-if="!registers.data?.length"
      class="rounded-lg border bg-white p-6 text-center text-sm text-gray-600"
    >
      No admissions are open at the moment.
    </div>

    <div
      v-for="register in registers.data"
      v-else
      :key="register.name"
      class="flex flex-col gap-3 rounded-lg border bg-white p-4 sm:flex-row sm:items-center sm:justify-between"
    >
      <div>
        <div class="font-medium text-gray-900">{{ register.title }}</div>
        <div class="mt-1 text-sm text-gray-600">
          {{ register.academic_year }} · Closes on
          {{ formatDate(register.end_date) }}
        </div>
        <div v-if="register.courses.length" class="mt-1 text-sm text-gray-600">
          {{ register.courses.join(', ') }}
        </div>
      </div>
      <Button
        variant="solid"
        label="Apply"
        @click="
          router.push({
            name: 'ApplyStart',
            params: { register: register.name },
          })
        "
      />
    </div>
  </div>
</template>

<script setup>
import { Button, ErrorMessage, LoadingText, createResource } from 'frappe-ui'
import { useRouter } from 'vue-router'
import { formatDate } from '@/utils/apply'

const router = useRouter()

const registers = createResource({
  url: 'education.api.admissions.get_open_registers',
  method: 'GET',
  auto: true,
})
</script>
