import { createLibrary, defineComponent } from '@openuidev/react-lang';
import { z } from 'zod';

export const panels = ['ReportSummary', 'ThroughputChart', 'ContextChart', 'BenchmarkComparison'];
export function makeLibrary(components) {
  const widgets = panels.map(name => defineComponent({
    name, props: z.object({}), component: components[name],
  }));
  widgets.push(defineComponent({
    name: 'ModelCard', props: z.object({ id: z.string() }), component: components.ModelCard,
  }));
  const Dashboard = defineComponent({
    name: 'Dashboard', props: z.object({ children: z.array(z.union(widgets.map(w => w.ref))) }),
    component: components.Dashboard,
  });
  return createLibrary({ components: [Dashboard, ...widgets], root: 'Dashboard' });
}

// Only the chart choice and verified local IDs enter the OpenUI program.
export function program(chart, rows) {
  const view = chart === 'ContextChart' ? 'ContextChart' : 'ThroughputChart';
  const cards = rows.map(row => 'ModelCard(' + JSON.stringify(row.id) + ')');
  return 'root = Dashboard(' + '[' + ['ReportSummary()', view + '()', 'BenchmarkComparison()', ...cards].join(', ') + '])';
}
