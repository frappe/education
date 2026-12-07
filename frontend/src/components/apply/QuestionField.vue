<template>
  <FormControl
    v-if="question.fieldtype === 'Check'"
    type="checkbox"
    :label="question.label"
    :description="question.help_text"
    :modelValue="modelValue === '1'"
    @update:modelValue="emit('update:modelValue', $event ? '1' : '0')"
  />
  <FormControl
    v-else
    :type="inputType"
    :label="question.label"
    :description="question.help_text"
    :required="Boolean(question.mandatory)"
    :options="options"
    :modelValue="modelValue"
    @update:modelValue="emit('update:modelValue', $event)"
  />
</template>

<script setup>
import { computed } from 'vue'
import { FormControl } from 'frappe-ui'

const INPUT_TYPES = {
  Data: 'text',
  'Small Text': 'textarea',
  Int: 'number',
  Float: 'number',
  Date: 'date',
  Select: 'select',
}

const props = defineProps({
  question: { type: Object, required: true },
  modelValue: { type: [String, Number], default: '' },
})
const emit = defineEmits(['update:modelValue'])

const inputType = computed(
  () => INPUT_TYPES[props.question.fieldtype] || 'text'
)
const options = computed(() =>
  props.question.fieldtype === 'Select'
    ? ['', ...props.question.options]
    : undefined
)
</script>
