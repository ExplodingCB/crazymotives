package com.crazymotives.mixin;

import net.minecraft.world.entity.vehicle.minecart.AbstractMinecart;
import net.minecraft.world.entity.vehicle.minecart.MinecartBehavior;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.gen.Accessor;

/**
 * {@code MinecartBehavior.minecart} is declared on the base class, so a
 * {@code @Shadow} in a mixin targeting {@code NewMinecartBehavior} cannot see
 * it ("field was not located in the target class"). Expose it from where it
 * actually lives instead.
 */
@Mixin(MinecartBehavior.class)
public interface MinecartBehaviorAccessor {

	@Accessor("minecart")
	AbstractMinecart crazymotives$minecart();
}
