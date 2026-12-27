import * as React from 'react'
import { Slot } from '@radix-ui/react-slot'
import { cva, type VariantProps } from 'class-variance-authority'
import { clsx } from 'clsx'
import { twMerge } from 'tailwind-merge'

const variants = cva(
  'cv-btn',
  {
    variants: {
      variant: {
        default: 'cv-btn-primary',
        outline: 'cv-btn-outline',
        ghost: 'cv-btn-ghost',
      },
      size: {
        default: 'cv-btn-md',
        sm: 'cv-btn-sm',
      },
    },
    defaultVariants: {
      variant: 'default',
      size: 'default',
    },
  },
)

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof variants> {
  asChild?: boolean
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, asChild = false, type = 'button', ...props }, ref) => {
    const Comp = asChild ? Slot : 'button'
    return (
      <Comp
        type={asChild ? undefined : type}
        className={twMerge(clsx(variants({ variant, size, className })))}
        ref={ref}
        {...props}
      />
    )
  },
)
Button.displayName = 'Button'
