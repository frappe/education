<template>
  <ol class="flex flex-wrap gap-2" aria-label="Application steps">
    <li v-for="(step, index) in steps" :key="step.key">
      <button
        type="button"
        class="rounded-full px-3 py-1 text-sm"
        :class="
          index === current
            ? 'bg-gray-900 text-white'
            : index < current
            ? 'bg-gray-200 text-gray-800 hover:bg-gray-300'
            : 'bg-white text-gray-500 border'
        "
        :aria-current="index === current ? 'step' : undefined"
        :disabled="index > current"
        @click="emit('select', index)"
      >
        {{ index + 1 }}. {{ step.label }}
      </button>
    </li>
  </ol>
</template>

<script setup>
defineProps({
  steps: { type: Array, required: true },
  current: { type: Number, required: true },
})
const emit = defineEmits(['select'])
</script>
