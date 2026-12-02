import { onBeforeUnmount, onMounted, ref } from 'vue'

export function useCompactTable(breakpoint = 1440) {
  const compactTable = ref(window.innerWidth < breakpoint)
  const updateCompactTable = () => { compactTable.value = window.innerWidth < breakpoint }

  onMounted(() => window.addEventListener('resize', updateCompactTable))
  onBeforeUnmount(() => window.removeEventListener('resize', updateCompactTable))

  return { compactTable }
}
