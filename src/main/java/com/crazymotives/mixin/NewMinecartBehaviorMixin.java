package com.crazymotives.mixin;

import com.crazymotives.block.HighSpeedRailBlock;
import net.minecraft.world.entity.vehicle.minecart.NewMinecartBehavior;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.gamerules.GameRule;
import net.minecraft.world.level.gamerules.GameRules;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

/**
 * Two fixes for the new ("minecart improvements") movement system:
 *
 * <ol>
 * <li>{@code getMaxSpeed} reads the {@code max_minecart_speed} game rule, which
 * is gated behind the minecart-improvements feature flag and is simply absent
 * from the rule map in a default world - {@code GameRules#get} then throws.
 * Since {@link AbstractMinecartMixin} puts the golden minecart on this
 * behavior in <em>every</em> world, the lookup falls back to the vanilla
 * default of 8 (8/20 = 0.4 blocks per tick).</li>
 * <li>The boost/brake code identifies powered rails with a hard
 * {@code state.is(Blocks.POWERED_RAIL)} check, which a custom rail block can
 * never satisfy; the high-speed rail is accepted as well so that it really
 * accelerates carts while powered and stops them while unpowered.</li>
 * </ol>
 */
@Mixin(NewMinecartBehavior.class)
public abstract class NewMinecartBehaviorMixin {

	@Redirect(
			method = "getMaxSpeed",
			at = @At(
					value = "INVOKE",
					target = "Lnet/minecraft/world/level/gamerules/GameRules;get(Lnet/minecraft/world/level/gamerules/GameRule;)Ljava/lang/Object;"))
	private static Object crazymotives$getMinecartSpeedRule(GameRules rules, GameRule<?> rule) {
		try {
			return rules.get(rule);
		} catch (IllegalArgumentException absentInThisWorld) {
			// Vanilla default of max_minecart_speed; /20 -> 0.4 blocks per tick.
			return Integer.valueOf(8);
		}
	}

	@Redirect(
			method = {"calculateBoostTrackSpeed", "calculateHaltTrackSpeed"},
			at = @At(
					value = "INVOKE",
					target = "Lnet/minecraft/world/level/block/state/BlockState;is(Ljava/lang/Object;)Z"))
	private static boolean crazymotives$boostOnHighSpeedRail(BlockState state, Object block) {
		return HighSpeedRailBlock.isPoweredRailLike(state, block);
	}
}
