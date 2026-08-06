package com.crazymotives.mixin;

import net.minecraft.world.entity.vehicle.minecart.NewMinecartBehavior;
import net.minecraft.world.level.gamerules.GameRule;
import net.minecraft.world.level.gamerules.GameRules;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

/**
 * {@code NewMinecartBehavior#getMaxSpeed} reads the {@code max_minecart_speed}
 * game rule, which is gated behind the "minecart improvements" feature flag and
 * is simply absent from a default world's rule map - where {@code GameRules#get}
 * throws IllegalArgumentException.
 *
 * <p>Because {@link AbstractMinecartMixin} puts our carts on the new behavior in
 * every world, that lookup must fall back to the vanilla default (8 -> 0.4
 * blocks/tick) instead of crashing.
 */
@Mixin(NewMinecartBehavior.class)
public abstract class NewMinecartBehaviorMixin {

	@Redirect(
			method = "getMaxSpeed",
			at = @At(
					value = "INVOKE",
					target = "Lnet/minecraft/world/level/gamerules/GameRules;get(Lnet/minecraft/world/level/gamerules/GameRule;)Ljava/lang/Object;"))
	private Object crazymotives$minecartSpeedRuleOrDefault(GameRules rules, GameRule<?> rule) {
		try {
			return rules.get(rule);
		} catch (IllegalArgumentException absentInThisWorld) {
			return Integer.valueOf(8);
		}
	}
}
