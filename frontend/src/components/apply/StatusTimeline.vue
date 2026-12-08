<template>
  <ol class="flex flex-col gap-3">
    <li v-for="step in steps" :key="step.label" class="flex items-center gap-3">
      <span
        class="grid h-6 w-6 place-items-center rounded-full text-xs"
        :class="
          step.done
            ? 'bg-green-600 text-white'
            : step.active
            ? 'bg-gray-900 text-white'
            : 'border bg-white text-gray-400'
        "
        aria-hidden="true"
      >
        {{ step.done ? '✓' : '' }}
      </span>
      <span
        class="text-sm"
        :class="step.done || step.active ? 'text-gray-900' : 'text-gray-500'"
      >
        {{ step.label }}
        <span v-if="step.date" class="text-gray-500">
          · {{ formatDate(step.date) }}
        </span>
      </span>
    </li>
  </ol>
</template>

<script setup>
import { computed } from 'vue'
import { formatDate } from '@/utils/apply'

// Position of each status on the happy path. Others end the timeline early.
const PROGRESS = {
  Applied: 1,
  'Under Review': 2,
  Interview: 2,
  Waitlisted: 2,
  Offered: 3,
  Approved: 4,
  Admitted: 5,
}

const props = defineProps({
  application: { type: Object, required: true },
})

const steps = computed(() => {
  const app = props.application
  const reached = PROGRESS[app.application_status] ?? 0
  return [
    { label: 'Submitted', date: app.submitted_on },
    { label: 'In review' },
    { label: 'Offer made', date: app.offered_on },
    { label: 'Offer accepted', date: app.responded_on },
    { label: 'Enrolled' },
  ].map((step, index) => ({
    ...step,
    done: index < reached,
    active: index === reached,
  }))
})
</script>
