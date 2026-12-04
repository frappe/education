<template>
  <Popover side="right" v-if="!event.status">
    <template #trigger>
      <div
        class="w-full p-2 rounded-6"
        :class="colorMap[event?.color]?.background_color || 'bg-green-100'"
      >
        <div
          class="flex gap-3 relative px-2 items-start"
          :class="
            event.from_time && [
              'border-l-2',
              colorMap[event?.color]?.border_color || 'border-green-600',
            ]
          "
        >
          <span
            class="lucide-circle size-4 shrink-0 text-black"
            aria-hidden="true"
          />

          <div class="flex flex-col whitespace-nowrap w-fit overflow-hidden">
            <p class=" text-sm-medium text-gray-800 text-ellipsis">
              {{ event.title }}
            </p>
            <p
              class=" text-xs text-gray-800 text-ellipsis"
              v-if="event.from_time"
            >
              {{ event.from_time }} - {{ event.to_time }}
            </p>
          </div>
        </div>
      </div>
    </template>
    <template #default>
      <!-- <div class="p-2">Popover content {{ event.color }}</div> -->

      <!-- container div -->
      <div class="flex flex-col gap-5 pt-5 px-6 pb-6">
        <!-- heading  -->
        <div class=" text-2xl-semibold">{{ event.title }}</div>

        <!-- event info container -->
        <div class="flex flex-col gap-4">
          <div class="flex gap-2 items-center">
            <span class="lucide-calendar size-4 shrink-0" aria-hidden="true" />
            <span class="text-sm"> {{ parseDate() }} </span>
          </div>
          <div class="flex gap-2 items-center" v-if="event.with">
            <span class="lucide-user size-4 shrink-0" aria-hidden="true" />
            <span class="text-sm"> {{ event.with }} </span>
          </div>
          <div
            class="flex gap-2 items-center"
            v-if="event.from_time && event.to_time"
          >
            <span class="lucide-clock size-4 shrink-0" aria-hidden="true" />
            <span class="text-sm">
              {{ event.from_time }} - {{ event.to_time }}
            </span>
          </div>
          <div class="flex gap-2 items-center" v-if="event.room">
            <span class="lucide-circle size-4 shrink-0" aria-hidden="true" />
            <span class="text-sm">
              Room No: &nbsp {{ event.room }}
            </span>
          </div>
        </div>
      </div>
    </template>
  </Popover>
  <div
    v-else
    class="w-full p-2 rounded-5"
    :class="event.background_color || 'bg-green-100'"
  >
    <div class="flex gap-3 relative px-2 items-start">
      <span
        class="lucide-circle size-4 shrink-0 text-black"
        aria-hidden="true"
      />

      <div class="flex flex-col whitespace-nowrap w-fit overflow-hidden">
        <p class=" text-sm-medium text-gray-800 text-ellipsis">
          {{ event.title }}
        </p>
        <p
          class=" text-xs text-gray-800 text-ellipsis"
          v-if="event.from_time"
        >
          {{ event.from_time }} - {{ event.to_time }}
        </p>
      </div>
    </div>
  </div>
</template>

<script setup>
import { Popover } from 'frappe-ui'

const props = defineProps({
  event: {
    type: Object,
    required: true,
  },
  date: {
    type: Date,
    required: true,
  },
})

let colorMap = {
  blue: {
    background_color: 'bg-blue-100',
    border_color: 'border-blue-600',
  },
  green: {
    background_color: 'bg-green-100',
    border_color: 'border-green-600',
  },
  red: {
    background_color: 'bg-red-100',
    border_color: 'border-red-600',
  },
  orange: {
    background_color: 'bg-orange-100',
    border_color: 'border-orange-600',
  },
  yellow: {
    background_color: 'bg-yellow-100',
    border_color: 'border-yellow-600',
  },
  teal: {
    background_color: 'bg-teal-100',
    border_color: 'border-teal-600',
  },
  violet: {
    background_color: 'bg-violet-100',
    border_color: 'border-violet-600',
  },
  cyan: {
    background_color: 'bg-cyan-100',
    border_color: 'border-cyan-600',
  },
  purple: {
    background_color: 'bg-purple-100',
    border_color: 'border-purple-600',
  },
  pink: {
    background_color: 'bg-pink-100',
    border_color: 'border-pink-600',
  },
  amber: {
    background_color: 'bg-amber-100',
    border_color: 'border-amber-600',
  },
}

function parseDate() {
  let date = props.date.toDateString().split(' ').slice(0, 3)
  let day = date[0]
  let eventDate = date[1] + ' ' + date[2]
  return `${day}, ${eventDate}`
}
</script>

<style></style>
