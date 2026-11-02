'use client';
import { useEffect, useRef, useState } from 'react';
import * as Dropdown from '@radix-ui/react-select';
import * as Popover from '@radix-ui/react-popover';
import { DayPicker } from 'react-day-picker';
import { CalendarDays, Check, ChevronDown, ChevronUp } from 'lucide-react';

export type SelectOption = { value: string; label: string; disabled?: boolean };
export function Select({
  value,
  onValueChange,
  options,
  placeholder = 'Select',
  disabled,
  id,
  'aria-label': label,
}: {
  value: string;
  onValueChange: (value: string) => void;
  options: SelectOption[];
  placeholder?: string;
  disabled?: boolean;
  id?: string;
  'aria-label': string;
}) {
  const ref = useRef<HTMLButtonElement>(null);
  const [container, setContainer] = useState<HTMLElement | undefined>();
  useEffect(() => {
    setContainer(ref.current?.closest('dialog') || undefined);
  }, []);
  return (
    <Dropdown.Root value={value} onValueChange={onValueChange} disabled={disabled}>
      <Dropdown.Trigger ref={ref} id={id} aria-label={label} className="select-trigger">
        <Dropdown.Value placeholder={placeholder} />
        <Dropdown.Icon>
          <ChevronDown size={16} aria-hidden="true" />
        </Dropdown.Icon>
      </Dropdown.Trigger>
      <Dropdown.Portal container={container}>
        <Dropdown.Content
          className="select-content"
          position="popper"
          sideOffset={6}
          collisionPadding={12}
        >
          <Dropdown.ScrollUpButton className="select-scroll">
            <ChevronUp size={16} />
          </Dropdown.ScrollUpButton>
          <Dropdown.Viewport className="select-viewport">
            {options
              .filter((o) => o.value)
              .map((option) => (
                <Dropdown.Item
                  key={option.value}
                  value={option.value}
                  disabled={option.disabled}
                  className="select-option"
                >
                  <Dropdown.ItemText>{option.label}</Dropdown.ItemText>
                  <Dropdown.ItemIndicator>
                    <Check size={15} aria-hidden="true" />
                  </Dropdown.ItemIndicator>
                </Dropdown.Item>
              ))}
          </Dropdown.Viewport>
          <Dropdown.ScrollDownButton className="select-scroll">
            <ChevronDown size={16} />
          </Dropdown.ScrollDownButton>
        </Dropdown.Content>
      </Dropdown.Portal>
    </Dropdown.Root>
  );
}

const fromKey = (key: string) => {
  const [y, m, d] = key.split('-').map(Number);
  return new Date(y, m - 1, d, 12);
};
const keyOf = (date: Date) =>
  `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
export function DatePicker({
  value,
  onValueChange,
  allowedDates,
  disabled,
  'aria-label': label,
  today,
}: {
  value: string;
  onValueChange: (value: string) => void;
  allowedDates: string[];
  disabled?: boolean;
  'aria-label': string;
  today?: string;
}) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLButtonElement>(null);
  const [container, setContainer] = useState<HTMLElement | undefined>();
  useEffect(() => {
    setContainer(ref.current?.closest('dialog') || undefined);
  }, []);
  const dates = [...new Set(allowedDates)].sort();
  const valid = new Set(dates);
  const first = dates[0] ? fromKey(dates[0]) : new Date();
  const last = dates.length ? fromKey(dates[dates.length - 1]) : first;
  const [month, setMonth] = useState(first);
  return (
    <Popover.Root
      open={open}
      onOpenChange={(next) => {
        if (next) setMonth(value && valid.has(value) ? fromKey(value) : first);
        setOpen(next);
      }}
    >
      <Popover.Trigger asChild>
        <button
          ref={ref}
          type="button"
          disabled={disabled || !dates.length}
          aria-label={label}
          className="select-trigger date-trigger"
        >
          <CalendarDays size={17} aria-hidden="true" />
          <span>
            {value && valid.has(value)
              ? new Intl.DateTimeFormat('en-IN', {
                  weekday: 'short',
                  day: 'numeric',
                  month: 'short',
                }).format(fromKey(value))
              : 'Choose date'}
          </span>
          <ChevronDown size={15} aria-hidden="true" />
        </button>
      </Popover.Trigger>
      <Popover.Portal container={container}>
        <Popover.Content
          className="calendar-popover"
          align="start"
          sideOffset={8}
          collisionPadding={12}
          aria-label={label}
        >
          <p className="calendar-title">Choose an appointment date</p>
          <DayPicker
            mode="single"
            selected={value && valid.has(value) ? fromKey(value) : undefined}
            onSelect={(date) => {
              if (date && valid.has(keyOf(date))) {
                onValueChange(keyOf(date));
                setOpen(false);
              }
            }}
            month={month}
            onMonthChange={setMonth}
            startMonth={first}
            endMonth={last}
            disabled={(date) => !valid.has(keyOf(date))}
            weekStartsOn={1}
            showOutsideDays
            autoFocus
            today={today ? fromKey(today) : undefined}
            navLayout="around"
          />
          <p className="calendar-help">
            Only dates with available appointment times can be selected.
          </p>
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}
